# company_website/company_website/utils.py
import frappe
from frappe import _

def validate_employee_access(employee_id):
    """Validate that current user has access to the employee data"""
    user_email = frappe.session.user
    
    # Check if user is the employee or has HR permissions
    employee = frappe.get_all("Employee",
        filters={"name": employee_id, "user_id": user_email},
        fields=["name"]
    )
    
    if employee:
        return True
    
    # Check if user has HR role
    user_roles = frappe.get_roles(user_email)
    if "HR Manager" in user_roles or "HR User" in user_roles:
        return True
    
    return False

def get_employee_from_user(user_email=None):
    """Get employee ID from user email"""
    if not user_email:
        user_email = frappe.session.user
    
    employee = frappe.get_all("Employee",
        filters={"user_id": user_email},
        fields=["name"]
    )
    
    return employee[0].name if employee else None