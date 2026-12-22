frappe.ui.form.on("Garment Order Style", {
    setup(frm) {
        frm.set_query("style_master",()=>({filters:{item_code:frm.doc.item_code,sample_status:"可生产"}}));
        frm.set_query("bom_no",()=>({filters:{item:frm.doc.item_code,docstatus:1,is_active:1}}));
    },
    async style_master(frm) {
        if(!frm.doc.style_master)return;
        const master=await frappe.db.get_doc("Garment Style Master",frm.doc.style_master);
        await frm.set_value("bom_no",master.bom_no);
        await frm.set_value("colour",master.colour);
        await frm.set_value("operation_template",master.operation_template);
    },
    async refresh(frm) {
        const status = frm.doc.garment_order ? await frappe.db.get_value('Garment Order', frm.doc.garment_order, 'status').then(r=>r.message.status) : '待投产';
        const planning = status === '待投产';
        ['garment_order','item_code','colour','size','quantity','style_master','bom_no','operation_template','entry_mode','operations'].forEach(field=>frm.set_df_property(field,'read_only',planning?0:1));
        if (planning) frm.add_custom_button("导入工序模板", async () => {
            if (!frm.doc.operation_template) return frappe.msgprint("请选择工序模板");
            const template = await frappe.db.get_doc("Garment Operation Template", frm.doc.operation_template);
            const apply = () => {
                frm.clear_table("operations");
                template.operations.forEach(row => frm.add_child("operations", {operation_name:row.operation_name,piece_rate:row.piece_rate}));
                frm.refresh_field("operations");
            };
            if (frm.doc.operations?.length) frappe.confirm("替换当前工序？", apply);
            else apply();
        });
        frm.add_custom_button("保存工序模板", () => frappe.prompt([{fieldname:"name",label:"模板名称",fieldtype:"Data",reqd:1}], async values => {
            await frappe.db.insert({doctype:"Garment Operation Template",template_name:values.name,operations:(frm.doc.operations||[]).map(row=>({operation_name:row.operation_name,piece_rate:row.piece_rate}))});
            frappe.show_alert("模板已保存");
        }));
        if (!frm.is_new() && status === "进行中" && frm.doc.bom_no) frm.add_custom_button("生成 ERPNext 生产工单", () => frappe.prompt([
            {fieldname:"source_warehouse",label:"原料仓库",fieldtype:"Link",options:"Warehouse",reqd:1},
            {fieldname:"wip_warehouse",label:"在制品仓库",fieldtype:"Link",options:"Warehouse",reqd:1},
            {fieldname:"fg_warehouse",label:"成品仓库",fieldtype:"Link",options:"Warehouse",reqd:1}
        ], async values=>{
            const result=await frappe.call("erpnext.garment.supply_chain.create_work_order",{style_name:frm.doc.name,...values});
            frappe.set_route("Form","Work Order",result.message);
        }));
        if (!frm.is_new() && status === "进行中" && frm.doc.entry_mode === "工票扫码") frm.add_custom_button("裁床打菲", () => frappe.prompt([
            {fieldname:"bed_number",label:"床号",fieldtype:"Data",reqd:1},
            {fieldname:"colour",label:"颜色",fieldtype:"Data"},
            {fieldname:"size",label:"尺码",fieldtype:"Data"},
            {fieldname:"quantity",label:"打菲数量",fieldtype:"Int",reqd:1},
            {fieldname:"bundle_size",label:"每扎件数",fieldtype:"Int",reqd:1}
        ], async values => {
            await frappe.call("erpnext.garment.api.generate_bundles",{style_id:frm.doc.name,...values});
            frappe.set_route("List","Garment Bundle",{order_style:frm.doc.name});
        }));
    }
});
