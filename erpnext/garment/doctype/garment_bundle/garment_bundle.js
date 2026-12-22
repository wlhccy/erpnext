frappe.ui.form.on("Garment Bundle", {
    refresh(frm) {
        if (frm.is_new()) return;
        frm.add_custom_button("打印工票二维码", async () => {
            const r = await frappe.call("erpnext.garment.api.qr_image",{doctype:frm.doctype,name:frm.doc.name});
            const win = window.open("");
            const title = win.document.createElement("p");
            title.textContent = frm.doc.name+" · 床号 "+frm.doc.bed_number+" · "+frm.doc.colour+" "+frm.doc.size+" · "+frm.doc.quantity+" 件";
            win.document.body.append(title);
            const img=win.document.createElement("img");
            img.onload=()=>win.print();
            img.src=r.message;
            img.width=180;
            win.document.body.append(img);
        });
    }
});
