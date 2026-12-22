frappe.ui.form.on("Garment Style Master", {
    setup(frm) {
        frm.set_query("bom_no", () => ({filters:{item:frm.doc.item_code,company:frm.doc.company,docstatus:1,is_active:1}}));
    },
    refresh(frm) {
        if (frm.is_new()) return;
        const wrapper=frm.fields_dict.photo_upload.$wrapper.empty();
        if (frm.doc.main_photo) wrapper.append($("<img>").attr("src",frm.doc.main_photo).css({maxWidth:"200px",maxHeight:"200px",display:"block",marginBottom:"10px"}));
        const box=$("<div>").text("拖拽款式图片到此处，或点击上传").css({border:"2px dashed #b7c9bf",borderRadius:"8px",padding:"24px",textAlign:"center",cursor:"pointer"});
        wrapper.append(box);
        box.on("click",()=>new frappe.ui.FileUploader({doctype:frm.doctype,docname:frm.doc.name,on_success:()=>frm.reload_doc()}));
        box.on("dragover",e=>e.preventDefault());
        box.on("drop",async e=>{
            e.preventDefault();
            for(const file of e.originalEvent.dataTransfer.files){
                if(!["image/jpeg","image/png","image/webp"].includes(file.type)) continue;
                const body=new FormData();
                body.append("file",file);body.append("doctype",frm.doctype);body.append("docname",frm.doc.name);body.append("is_private","1");
                const response=await fetch("/api/method/upload_file",{method:"POST",headers:{"X-Frappe-CSRF-Token":frappe.csrf_token},body});
                if(!response.ok)return frappe.msgprint("图片上传失败");
            }
            frm.reload_doc();
        });
        frm.add_custom_button("查看物料清单",()=>{if(frm.doc.bom_no)frappe.set_route("Form","BOM",frm.doc.bom_no);else frappe.set_route("List","BOM",{item:frm.doc.item_code});});
    }
});
