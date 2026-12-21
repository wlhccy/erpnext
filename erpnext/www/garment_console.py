import frappe
from frappe.sessions import get_csrf_token

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/garment-console"
        raise frappe.Redirect
    if frappe.session.user != "Administrator" and frappe.get_user().doc.user_type != "System User":
        frappe.throw("请使用系统用户登录", frappe.PermissionError)
    context.csrf = get_csrf_token()
    context.username = frappe.session.user
    context.default_company = frappe.defaults.get_user_default("Company") or ""
