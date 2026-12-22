frappe.ui.form.on("Garment Order", {
    refresh(frm) {
        if (frm.is_new()) return;
        const workflow = "erpnext.garment.workflow.";
        frappe.call(workflow + "order_progress", {order_name: frm.doc.name}).then(response => {
            const progress = response.message;
            const wrapper = frm.fields_dict.progress_html.$wrapper.empty();
            wrapper.append($("<p>").text("整体进度 " + progress.percent + "%　计划工序成本 " + progress.expected_cost + " 元　已登记计件 " + progress.earned + " 元"));
            const table = $("<table>").addClass("table table-bordered");
            table.append($("<tr>").append(["款式","上数方式","计划件数","工序","完成","剩余","计件金额"].map(value => $("<th>").text(value))));
            progress.styles.forEach(style => style.operations.forEach(operation => table.append($("<tr>").append(
                [style.item,style.mode,style.quantity,operation.name,operation.done,operation.remaining,operation.earned].map(value => $("<td>").text(value))
            ))));
            wrapper.append(table);
        });
        if (frm.doc.status !== "已完成") {
            frm.add_custom_button("物料需求与采购", () => frappe.prompt([
                {fieldname:"warehouse",label:"备料仓库",fieldtype:"Link",options:"Warehouse",reqd:1,default:frm.doc.material_warehouse,get_query:()=>({filters:{company:frm.doc.company,is_group:0,disabled:0}})}
            ], async values => {
                const result=await frappe.call("erpnext.garment.supply_chain.material_plan",{order_name:frm.doc.name,warehouse:values.warehouse});
                const dialog=new frappe.ui.Dialog({title:"订单物料需求",fields:[{fieldtype:"HTML",fieldname:"table"}]});
                const table=$("<table>").addClass("table table-bordered");
                table.append($("<tr>").append(["物料","单位","需求量","现有量","预计库存","采购缺口"].map(value=>$("<th>").text(value))));
                result.message.rows.forEach(row=>table.append($("<tr>").append([row.item_name,row.uom,row.required,row.actual,row.projected,row.shortage].map(value=>$("<td>").text(value)))));
                dialog.fields_dict.table.$wrapper.append(table);
                dialog.set_primary_action("生成采购申请",async()=>{
                    const response=await frappe.call("erpnext.garment.supply_chain.create_material_request",{order_name:frm.doc.name,warehouse:values.warehouse});
                    dialog.hide();
                    frappe.set_route("Form","Material Request",response.message);
                });
                dialog.show();
            }));
        }
        if (frm.doc.status === "待投产") {
            frm.add_custom_button("导入销售订单款式", () => frappe.prompt([
                {fieldname:"template_name",label:"默认工序模板",fieldtype:"Link",options:"Garment Operation Template",reqd:1},
                {fieldname:"entry_mode",label:"上数方式",fieldtype:"Select",options:"订单扫码\n工票扫码",default:"订单扫码",reqd:1}
            ], async values => {
                const result = await frappe.call(workflow+"import_sales_order",{order_name:frm.doc.name,...values});
                frappe.show_alert("已导入 "+result.message.length+" 个款式");
                frm.reload_doc();
            }));
            frm.add_custom_button("确认投产", () => frappe.confirm("确认投产？投产后锁定订单款式及工序单价。", async () => {
                await frappe.call(workflow+"release_order",{order_name:frm.doc.name});
                frm.reload_doc();
            }));
        }
        if (frm.doc.status === "进行中") {
            frm.add_custom_button("完成结单", () => frappe.confirm("确认结单？所有款式工序必须全部完成。", async () => {
                await frappe.call(workflow+"complete_order",{order_name:frm.doc.name});
                frm.reload_doc();
            }));
        }
        if (frm.doc.status === "已完成") {
            frm.add_custom_button("生成发货单", async () => {
                const response = await frappe.call(workflow+"prepare_delivery",{order_name:frm.doc.name});
                const documents = frappe.model.sync(response.message);
                frappe.set_route("Form", documents[0].doctype, documents[0].name);
            });
        }
        frm.add_custom_button("订单二维码", () => frappe.call("erpnext.garment.api.qr_image", {doctype: frm.doctype, name: frm.doc.name}).then(r => {
            const dialog = new frappe.ui.Dialog({title: "订单二维码", fields: [{fieldtype: "HTML", fieldname: "qr"}]});
            dialog.fields_dict.qr.$wrapper.append($("<img>").attr("src", r.message).css("max-width", "280px"));
            dialog.set_primary_action("打印", () => {
                const win = window.open("");
                const img = win.document.createElement("img");
                img.onload = () => win.print();
                img.src = r.message;
                win.document.body.append(img);
            });
            dialog.show();
        }));
        frm.add_custom_button("月度计件工资", () => frappe.prompt([{fieldname:"month",label:"月份 (YYYY-MM)",fieldtype:"Data", reqd:1, default:frappe.datetime.get_today().slice(0,7)}], async values => {
            const response = await frappe.call("erpnext.garment.api.wage_summary",{month:values.month,company:frm.doc.company});
            const dialog = new frappe.ui.Dialog({title:"月度计件工资",fields:[{fieldtype:"HTML",fieldname:"results"}]});
            const body = $("<table>").addClass("table table-bordered");
            body.append($("<tr>").append(["员工","数量","计件金额"].map(text=>$("<th>").text(text))));
            response.message.forEach(row => body.append($("<tr>").append([row.employee_name,row.quantity,row.amount].map(value=>$("<td>").text(value)))));
            dialog.fields_dict.results.$wrapper.append(body);
            dialog.show();
        }));
        frm.add_custom_button("款式管理", () => frappe.set_route("List", "Garment Order Style", {garment_order: frm.doc.name}));
        const box = $("<div>").css({border:"2px dashed #a3bdb1",padding:"24px",textAlign:"center",cursor:"pointer"}).text("拖拽图片到此处，或点击上传");
        frm.fields_dict.photo_upload.$wrapper.empty().append(box);
        box.on("click", () => new frappe.ui.FileUploader({doctype:frm.doctype,docname:frm.doc.name,on_success:()=>frm.reload_doc()}));
        box.on("dragover", e => e.preventDefault());
        box.on("drop", async e => {
            e.preventDefault();
            for (const file of e.originalEvent.dataTransfer.files) {
                if (!["image/jpeg","image/png","image/webp"].includes(file.type)) continue;
                const body = new FormData();
                body.append("file", file);
                body.append("doctype", frm.doctype);
                body.append("docname", frm.doc.name);
                body.append("is_private", "1");
                const response = await fetch("/api/method/upload_file", {method:"POST", headers:{"X-Frappe-CSRF-Token":frappe.csrf_token},body});
                if (!response.ok) return frappe.msgprint("上传失败");
            }
            frm.reload_doc();
        });
    }
});
