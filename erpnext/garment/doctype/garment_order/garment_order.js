frappe.ui.form.on("Garment Order", {
    refresh(frm) {
        if (frm.is_new()) return;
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
