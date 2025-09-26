# apnemy_website/api.py - UPDATED
import frappe
from frappe import _
from frappe.utils import get_fullname, global_date_format
from frappe.website.utils import get_html_content_based_on_type, find_first_image
from frappe.utils import now_datetime ,random_string
from frappe.utils import getdate, add_days
from frappe.utils import formatdate
from frappe.auth import LoginManager
import json


@frappe.whitelist(allow_guest=True)
def get_blog_post(route_or_slug):
    """Get single blog post by route or slug"""
    try:
        # Try to find by complete route first
        post_name = frappe.db.get_value("Blog Post", {"route": route_or_slug}, "name")
        
        # If not found by route, try by name (ID)
        if not post_name:
            post_name = frappe.db.get_value("Blog Post", {"name": route_or_slug}, "name")
        
        # If still not found, try to find by title similarity
        if not post_name:
            # Clean the slug for title search
            clean_title = route_or_slug.replace('-', ' ').replace('_', ' ').title()
            posts = frappe.get_all("Blog Post", 
                filters={"published": 1, "title": ["like", f"%{clean_title}%"]},
                fields=["name", "title", "route"],
                limit=1
            )
            if posts:
                post_name = posts[0]["name"]
        
        if not post_name:
            # Get all published posts for debugging
            all_posts = frappe.get_all("Blog Post", 
                filters={"published": 1},
                fields=["name", "title", "route"]
            )
            return {
                "success": False, 
                "message": f"Blog post '{route_or_slug}' not found",
                "available_posts": all_posts
            }
        
        post = frappe.get_doc("Blog Post", post_name)
        
        if not post.published:
            return {"success": False, "message": "Blog post is not published"}
        
        # Get blogger details
        blogger_info = {}
        if post.blogger:
            try:
                blogger = frappe.get_doc("Blogger", post.blogger)
                blogger_info = {
                    "full_name": blogger.full_name,
                    "avatar": blogger.avatar,
                    "bio": blogger.bio
                }
            except:
                blogger_info = {"full_name": post.blogger}
        
        # Get content based on content type
        content = get_html_content_based_on_type(post, "content", post.content_type)
        
        # Find first image in content if no meta image
        cover_image = post.meta_image or find_first_image(content)
        
        # Get category info
        category_info = {}
        if post.blog_category:
            try:
                category = frappe.get_doc("Blog Category", post.blog_category)
                category_info = {
                    "name": category.name,
                    "title": category.title,
                    "route": category.route,
                    "description": category.description
                }
            except:
                category_info = {"name": post.blog_category}
        
        # Get comment count
        comment_count = frappe.db.count("Comment", {
            "comment_type": "Comment",
            "reference_doctype": "Blog Post",
            "reference_name": post.name
        })
        
        # Get like count
        like_count = frappe.db.count("Comment", {
            "comment_type": "Like",
            "reference_doctype": "Blog Post",
            "reference_name": post.name
        })
        
        return {
            "success": True,
            "data": {
                "name": post.name,
                "title": post.title,
                "content": content,
                "published_on": post.published_on,
                "published_on_formatted": global_date_format(post.published_on),
                "blogger": post.blogger,
                "blogger_info": blogger_info,
                "blog_intro": post.blog_intro,
                "meta_image": post.meta_image,
                "cover_image": cover_image,
                "read_time": post.read_time,
                "blog_category": post.blog_category,
                "category_info": category_info,
                "route": post.route,
                "featured": post.featured,
                "comment_count": comment_count,
                "like_count": like_count,
                "author_name": get_fullname(post.owner)
            }
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Blog Post API Error")
        return {"success": False, "message": f"Error fetching blog post: {str(e)}"}

@frappe.whitelist(allow_guest=True)
def get_blog_posts(page=1, limit=10, category=None, featured=None):
    """Get published blog posts"""
    try:
        page = int(page)
        limit = int(limit)
        start = (page - 1) * limit
        
        filters = {"published": 1}
        if category:
            filters["blog_category"] = category
        if featured is not None:
            filters["featured"] = featured
        
        posts = frappe.get_all("Blog Post",
            filters=filters,
            fields=["name", "title", "blog_intro", "blogger", "published_on", 
                   "route", "meta_image", "read_time", "blog_category", "featured"],
            order_by="featured desc, published_on desc",
            start=start,
            limit=limit
        )
        
        # Get blogger details and additional info
        for post in posts:
            if post.blogger:
                try:
                    blogger = frappe.get_doc("Blogger", post.blogger)
                    post["blogger_name"] = blogger.full_name
                    post["blogger_avatar"] = blogger.avatar
                except:
                    post["blogger_name"] = post.blogger
                    post["blogger_avatar"] = None
            
            # Get comment count
            post["comment_count"] = frappe.db.count("Comment", {
                "comment_type": "Comment",
                "reference_doctype": "Blog Post",
                "reference_name": post["name"]
            })
            
            # Get like count
            post["like_count"] = frappe.db.count("Comment", {
                "comment_type": "Like",
                "reference_doctype": "Blog Post",
                "reference_name": post["name"]
            })
        
        # Get total count for pagination
        total = frappe.db.count("Blog Post", filters=filters)
        
        return {
            "success": True,
            "posts": posts,
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": (total + limit - 1) // limit  # Ceiling division
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Blog API Error")
        return {"success": False, "message": _("Error fetching blog posts")}

@frappe.whitelist(allow_guest=True)
def get_blog_categories():
    """Get all blog categories with post counts"""
    try:
        categories = frappe.get_all("Blog Category",
            fields=["name", "title", "description", "route"],
            order_by="title"
        )
        
        # Add post count for each category
        for category in categories:
            category["post_count"] = frappe.db.count("Blog Post", {
                "blog_category": category["name"],
                "published": 1
            })
        
        return {"success": True, "categories": categories}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Blog Categories API Error")
        return {"success": False, "message": _("Error fetching categories")}

@frappe.whitelist(allow_guest=True)
def search_blog_posts(query, page=1, limit=10):
    """Search blog posts"""
    try:
        page = int(page)
        limit = int(limit)
        start = (page - 1) * limit
        
        # Use Frappe's built-in search functionality
        posts = frappe.get_all("Blog Post",
            filters={"published": 1},
            or_filters={
                "title": ["like", f"%{query}%"],
                "content": ["like", f"%{query}%"],
                "blog_intro": ["like", f"%{query}%"]
            },
            fields=["name", "title", "blog_intro", "blogger", "published_on", 
                   "route", "meta_image", "read_time", "blog_category"],
            order_by="published_on desc",
            start=start,
            limit=limit
        )
        
        # Get total count for pagination
        total = frappe.db.count("Blog Post", {
            "published": 1,
            "title": ["like", f"%{query}%"]
        })
        
        return {
            "success": True,
            "posts": posts,
            "total": total,
            "page": page,
            "limit": limit,
            "query": query
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Blog Search API Error")
        return {"success": False, "message": _("Error searching blog posts")}





  
# ==================== AUTH API ENDPOINTS ====================
import frappe
from frappe.auth import LoginManager
import requests

def add_website_role(user_email):
    """Customer User role is assigned"""
    user = frappe.get_doc("User", user_email)
    if not any(role.role == "Customer" for role in user.roles):
        user.append("roles", {"role": "Customer"})
        user.save(ignore_permissions=True)
    return user


@frappe.whitelist(allow_guest=True)
def unified_signup(provider="password", email=None, first_name=None, last_name=None, password=None, id_token=None, redirect_to=None):
    """
    Signup with password or Google:
    - provider='password' → normal signup
    - provider='google' → signup with Google id_token
    """
    try:
        if provider == "google":
            # Verify Google Token
            resp = requests.get(f"https://oauth2.googleapis.com/tokeninfo?id_token={id_token}")
            if resp.status_code != 200:
                return {"success": False, "message": "Invalid Google token"}
            
            data = resp.json()
            email = data["email"]
            first_name = data.get("given_name")
            last_name = data.get("family_name")

            if not frappe.db.exists("User", email):
                user = frappe.get_doc({
                    "doctype": "User",
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "send_welcome_email": 0,
                    "user_type": "Website User",
                    "enabled": 1
                })
                user.insert(ignore_permissions=True)

            # Always add Website User role
            add_website_role(email)

            # Auto login
            frappe.local.login_manager = LoginManager()
            frappe.local.login_manager.user = email
            frappe.local.login_manager.post_login()

            return {"success": True, "message": "Signed up with Google", "user": {"email": email}}

        else:
            # Password signup
            if frappe.db.exists("User", email):
                return {"success": False, "message": "User already exists"}
            
            user = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "new_password": password,
                "send_welcome_email": 1,
                "user_type": "Website User",
                "enabled": 1
            })
            user.insert(ignore_permissions=True)

            # Always add Website User role
            add_website_role(email)

            return {"success": True, "message": "Account created successfully"}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Unified Signup Error")
        return {"success": False, "message": f"Signup failed: {str(e)}"}


@frappe.whitelist()
def change_password(old_password, new_password):
    """Change password for logged-in user"""
    try:
        from frappe.utils.password import check_password, update_password
        
        user_id = frappe.session.user
        
        if user_id in ["Guest", "guest"]:
            return {
                "success": False,
                "message": _("Not logged in")
            }
        
        # Verify old password
        try:
            check_password(user_id, old_password)
        except frappe.exceptions.AuthenticationError:
            return {
                "success": False,
                "message": _("Current password is incorrect")
            }
        
        # Update to new password
        update_password(user_id, new_password)
        
        # Log the password change
        frappe.logger().info(f"Password changed for user: {user_id}")
        
        return {
            "success": True,
            "message": _("Password changed successfully")
        }
        
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Change Password Error")
        return {
            "success": False,
            "message": _("Error changing password: {0}").format(str(e))
        }


@frappe.whitelist()
def update_user_profile(profile_data):
    """Update profile info for the logged-in user"""
    try:
        user_id = frappe.session.user
        if not user_id or user_id in ["Guest", "guest"]:
            return {"success": False, "message": _("Not logged in")}

        # Parse the profile data if it's a string
        if isinstance(profile_data, str):
            import json
            profile_data = json.loads(profile_data)

        user = frappe.get_doc("User", user_id)
        
        # Update allowed fields
        allowed_fields = [
            "first_name", "middle_name", "last_name", "phone", 
            "mobile_no", "language", "time_zone", "birth_date",
            "gender", "location", "bio", "interest", "email_signature"
        ]
        
        for field in allowed_fields:
            if field in profile_data:
                user.set(field, profile_data[field])
        
        # Handle full_name update
        if "first_name" in profile_data or "last_name" in profile_data:
            first_name = profile_data.get("first_name", user.first_name)
            last_name = profile_data.get("last_name", user.last_name)
            user.full_name = f"{first_name} {last_name}".strip()
        
        user.save(ignore_permissions=True)
        
        return {
            "success": True, 
            "message": _("Profile updated successfully"),
            "user": {
                "first_name": user.first_name,
                "middle_name": user.middle_name or "",
                "last_name": user.last_name,
                "full_name": user.full_name,
                "phone": user.phone or "",
                "mobile_no": user.mobile_no or "",
                "language": user.language or "en",
                "time_zone": user.time_zone or "Asia/Kolkata",
                "birth_date": user.birth_date or "",
                "gender": user.gender or "",
                "location": user.location or "",
                "bio": user.bio or "",
                "interest": user.interest or "",
                "email_signature": user.email_signature or ""
            }
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Update User Profile API Error")
        return {
            "success": False,
            "message": _("Error updating user profile: {0}").format(str(e))
        }

@frappe.whitelist()
def get_user_profile():
    """Get profile info for the logged-in user"""
    try:
        user_id = frappe.session.user
        if not user_id or user_id in ["Guest", "guest"]:
            return {"success": False, "message": _("Not logged in")}

        user = frappe.get_doc("User", user_id)

        # Collect roles, excluding system/internal roles
        roles = [
            r.role for r in user.roles
            if r.role not in ["Guest", "All"]
        ]

        # Split full_name for first_name and last_name if needed
        full_name_parts = user.full_name.split(" ") if user.full_name else []
        
        profile = {
            "user_id": user.name,
            "email": user.email,
            "full_name": user.full_name,
            "first_name": user.first_name or (full_name_parts[0] if full_name_parts else ""),
            "middle_name": user.middle_name or "",
            "last_name": user.last_name or (full_name_parts[1] if len(full_name_parts) > 1 else ""),
            "username": user.username or "",
            "phone": user.phone or "",
            "mobile_no": user.mobile_no or "",
            "language": user.language or "en",
            "time_zone": user.time_zone or "Asia/Kolkata",
            "user_image": user.user_image or None,
            "roles": roles,
            "birth_date": user.birth_date or "",
            "gender": user.gender or "",
            "location": user.location or "",
            "bio": user.bio or "",
            "interest": user.interest or "",
            "email_signature": user.email_signature or ""
        }

        return {"success": True, "user": profile}

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "User Profile API Error")
        return {
            "success": False,
            "message": _("Error fetching user profile: {0}").format(str(e))
        }



# ==================== EMPLOYEE HR API ENDPOINTS ====================
@frappe.whitelist()
def get_employee_profile():
    """Get full employee profile for logged in user"""
    try:
        if frappe.session.user == "Guest":
            return {"success": False, "message": _("Login required")}

        user_email = frappe.session.user

        # Get the employee linked to this user
        employee = frappe.get_all(
            "Employee",
            filters={"user_id": user_email},
            fields=["name"],
            limit_page_length=1
        )

        if not employee:
            return {"success": False, "message": _("No employee record found")}

        # Fetch the full document
        emp_doc = frappe.get_doc("Employee", employee[0].name)

        # Convert to dictionary to include all fields
        emp_data = emp_doc.as_dict()

        return {"success": True, "employee": emp_data}

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Employee Profile API Error")
        return {"success": False, "message": _("Error fetching employee profile")}



def is_employee_user(user_email=None):
    """Check if user is an employee"""
    if not user_email:
        user_email = frappe.session.user
    
    if user_email == "Administrator" or user_email == "Guest":
        return False
    
    employee = frappe.db.exists("Employee", {"user_id": user_email, "status": "Active"})
    return bool(employee)

def get_employee_from_user(user_email=None):
    """Get employee record from user email"""
    if not user_email:
        user_email = frappe.session.user
    
    employee = frappe.get_all("Employee",
        filters={"user_id": user_email, "status": "Active"},
        fields=["name", "employee_name", "company", "department", "designation"],
        limit=1
    )
    
    return employee[0] if employee else None

# Fixed API endpoints with proper error handling and authentication



@frappe.whitelist(allow_guest=False)
def get_leave_types():
    """
    Get available leave types for an employee, with a specific set of fields.
    This function has been updated to include additional fields requested
    by the user.
    """
    try:
        user_email = frappe.session.user
        
        # Check authentication
        if user_email == "Guest":
            frappe.throw(_("Authentication required"), frappe.AuthenticationError)
        
        if not is_employee_user(user_email):
            frappe.throw(_("Employee access required"), frappe.PermissionError)
        
        employee = get_employee_from_user(user_email)
        if not employee:
            frappe.throw(_("No employee record found for this user"))
        
        # Define the desired fields to be returned.
        # Check which fields exist in the database table before querying to prevent errors.
        leave_type_fields = ["name", "leave_type_name"]
        
        # Get all column names from the "Leave Type" DocType to check for field existence
        table_fields = frappe.db.get_table_columns("Leave Type")
        
        # Add the requested fields if they exist in the database table
        if "max_leaves_allowed" in table_fields:
            leave_type_fields.append("max_leaves_allowed")
        if "is_carry_forward" in table_fields:
            leave_type_fields.append("is_carry_forward")
        if "max_continuous_days_allowed" in table_fields:
            leave_type_fields.append("max_continuous_days_allowed")
        if "include_holiday" in table_fields:
            leave_type_fields.append("include_holiday")
        if "is_lwp" in table_fields:
            leave_type_fields.append("is_lwp")
        if "is_optional_leave" in table_fields:
            leave_type_fields.append("is_optional_leave")
        if "allow_negative" in table_fields:
            leave_type_fields.append("allow_negative")
        if "applicable_after" in table_fields:
            leave_type_fields.append("applicable_after")
        
        # Build filters based on available fields to ensure a valid query
        filters = {}
        if "is_active" in table_fields:
            filters["is_active"] = 1
        elif "disabled" in table_fields:
            filters["disabled"] = 0
        
        # The 'allow_negative' filter from the original code is still relevant.
        if "allow_negative" in table_fields:
            leave_type_fields.append("allow_negative")
        
        leave_types = frappe.get_all("Leave Type",
            filters=filters,
            fields=leave_type_fields,
            order_by="leave_type_name"
        )
        
        return {"success": True, "leave_types": leave_types}
        
    except frappe.AuthenticationError:
        frappe.local.response.http_status_code = 401
        return {"success": False, "message": "Authentication required"}
    except frappe.PermissionError:
        frappe.local.response.http_status_code = 403
        return {"success": False, "message": "Access denied. Employee access required."}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Leave Types API Error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": str(e)}


@frappe.whitelist(allow_guest=False)
def get_employee_payslips(year=None, month=None):
    """Get payslips for logged in employee"""
    try:
        user_email = frappe.session.user
        
        if user_email == "Guest":
            frappe.throw(_("Authentication required"), frappe.AuthenticationError)
        
        if not is_employee_user(user_email):
            frappe.throw(_("Employee access required"), frappe.PermissionError)
        
        employee = get_employee_from_user(user_email)
        if not employee:
            frappe.throw(_("No employee record found for this user"))
        
        employee_id = employee.name
        
        # Build filters
        filters = {"employee": employee_id, "docstatus": 1}
        if year and month:
            filters["start_date"] = [">=", f"{year}-{month:02d}-01"]
            filters["end_date"] = ["<=", f"{year}-{month:02d}-31"]
        
        payslips = frappe.get_all("Salary Slip",
            filters=filters,
            fields=["name", "month", "fiscal_year", "gross_pay", "total_deduction", 
                   "net_pay", "start_date", "end_date", "posting_date"],
            order_by="posting_date desc"
        )
        
        return {"success": True, "payslips": payslips}
        
    except frappe.AuthenticationError:
        frappe.local.response.http_status_code = 401
        return {"success": False, "message": "Authentication required"}
    except frappe.PermissionError:
        frappe.local.response.http_status_code = 403
        return {"success": False, "message": "Access denied"}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Payslip API Error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": str(e)}

@frappe.whitelist(allow_guest=False)
def get_employee_attendance(year=None, month=None):
    """Get attendance records for logged in employee"""
    try:
        user_email = frappe.session.user
        
        if user_email == "Guest":
            frappe.throw(_("Authentication required"), frappe.AuthenticationError)
        
        if not is_employee_user(user_email):
            frappe.throw(_("Employee access required"), frappe.PermissionError)
        
        employee = get_employee_from_user(user_email)
        if not employee:
            frappe.throw(_("No employee record found for this user"))
        
        employee_id = employee.name
        
        # Build date range
        if not year:
            year = getdate().year
        if not month:
            month = getdate().month
        
        start_date = f"{year}-{month:02d}-01"
        end_date = getdate(f"{year}-{month:02d}-01")
        # Get last day of month
        if month == 12:
            end_date = getdate(f"{year + 1}-01-01")
            end_date = add_days(end_date, -1)
        else:
            end_date = getdate(f"{year}-{month + 1:02d}-01")
            end_date = add_days(end_date, -1)
        
        attendance = frappe.get_all("Attendance",
            filters={
                "employee": employee_id,
                "attendance_date": ["between", [start_date, str(end_date)]],
                "docstatus": ["!=", 2]
            },
            fields=["attendance_date", "status", "working_hours", "leave_type", 
                   "in_time", "out_time"],
            order_by="attendance_date desc"
        )
        
        return {"success": True, "attendance": attendance}
        
    except frappe.AuthenticationError:
        frappe.local.response.http_status_code = 401
        return {"success": False, "message": "Authentication required"}
    except frappe.PermissionError:
        frappe.local.response.http_status_code = 403
        return {"success": False, "message": "Access denied"}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Attendance API Error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": str(e)}

@frappe.whitelist(allow_guest=False)
def get_employee_leaves(year=None):
    """Get leave applications for logged in employee"""
    try:
        user_email = frappe.session.user
        
        if user_email == "Guest":
            frappe.throw(_("Authentication required"), frappe.AuthenticationError)
        
        if not is_employee_user(user_email):
            frappe.throw(_("Employee access required"), frappe.PermissionError)
        
        employee = get_employee_from_user(user_email)
        if not employee:
            frappe.throw(_("No employee record found for this user"))
        
        employee_id = employee.name
        
        if not year:
            year = getdate().year
        
        # Check which fields exist in Leave Application table
        table_fields = frappe.db.get_table_columns("Leave Application")
        
        # Build fields list based on what exists
        fields = [ "name" ,
            "owner",
            "creation",
            "modified",
            "modified_by",
            "docstatus",
            "idx",
            "naming_series",
            "employee",
            "employee_name",
            "leave_type",
            "company",
            "department",
            "from_date",
            "to_date",
            "half_day",
            "half_day_date",
            "total_leave_days",
            "leave_balance",
            "leave_approver",
            "leave_approver_name",
            "follow_via_email",
            "posting_date",
            "status"
            ]
        
        if "total_leave_days" in table_fields:
            fields.append("total_leave_days")
        if "reason" in table_fields:
            fields.append("reason")
        elif "description" in table_fields:
            fields.append("description")
        
        leaves = frappe.get_all("Leave Application",
            filters={
                "employee": employee_id,
                "docstatus": ["!=", 2],
                "from_date": [">=", f"{year}-01-01"],
                "to_date": ["<=", f"{year}-12-31"]
            },
            fields=fields,
            order_by="from_date desc"
                                
        )
        
        return {"success": True, "leaves": leaves}
        
    except frappe.AuthenticationError:
        frappe.local.response.http_status_code = 401
        return {"success": False, "message": "Authentication required"}
    except frappe.PermissionError:
        frappe.local.response.http_status_code = 403
        return {"success": False, "message": "Access denied"}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Leave API Error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": str(e)}





@frappe.whitelist(allow_guest=False, methods=["POST"])
def apply_leave():
    """Apply for leave - fixed version"""
    try:
        # Get data from request
        data = frappe.local.form_dict
        
        user_email = frappe.session.user
        if not is_employee_user(user_email):
            return {"success": False, "message": "Employee access required"}
        
        employee = get_employee_from_user(user_email)
        if not employee:
            return {"success": False, "message": "No employee record found"}
        
        # Create leave application
        leave_app = frappe.get_doc({
            "doctype": "Leave Application",
            "employee": employee["name"],
            "employee_name": employee.get("employee_name", ""),
            "leave_type": data.get("leave_type"),
            "from_date": data.get("from_date"),
            "to_date": data.get("to_date"),
            "reason": data.get("reason") or data.get("description", ""),
            "half_day": int(data.get("half_day", 0)),
            "half_day_date": data.get("half_day_date") if data.get("half_day") else None,
            "company": employee.get("company"),
            "department": employee.get("department")
        })
        
        leave_app.insert()
        
        return {
            "success": True,
            "message": "Leave application created successfully",
            "leave_application": leave_app.name
        }
        
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Apply Leave Error")
        return {"success": False, "message": str(e)}

      


@frappe.whitelist()
def get_my_reporting_chain():
    """
    Returns the logged-in employee with their top-level manager chain (with images).
    """
    try:
        # Find employee linked to logged-in user
        user_id = frappe.session.user
        employee = frappe.db.get_value(
            "Employee",
            {"user_id": user_id, "status": "Active"},  # Only active employees
            ["name", "employee_name", "designation", "reports_to", "image", "department"],
            as_dict=True
        )
        
        if not employee:
            return {
                "success": False,
                "message": _("No active employee record found for this user")
            }

        # Recursive function to get manager chain
        def get_manager_chain(emp, visited_employees=None):
            """
            Build manager chain recursively with circular reference protection
            """
            if visited_employees is None:
                visited_employees = set()
            
            # Prevent infinite loops from circular references
            if emp["name"] in visited_employees:
                frappe.log_error(
                    f"Circular reference detected in reporting chain for employee {emp['name']}", 
                    "Reporting Chain Error"
                )
                return emp
            
            visited_employees.add(emp["name"])
            
            # If no manager, this is the top-level employee
            if not emp.get("reports_to"):
                return emp
            
            # Get manager details
            try:
                manager = frappe.db.get_value(
                    "Employee",
                    {"name": emp["reports_to"], "status": "Active"},
                    ["name", "employee_name", "designation", "reports_to", "image", "department"],
                    as_dict=True
                )
                
                if not manager:
                    # Manager not found or inactive, return current employee as top
                    frappe.log_error(
                        f"Manager {emp['reports_to']} not found or inactive for employee {emp['name']}", 
                        "Reporting Chain Warning"
                    )
                    return emp
                
                # Nest current employee under manager
                manager["children"] = [emp]
                
                # Continue up the chain
                return get_manager_chain(manager, visited_employees.copy())
                
            except Exception as e:
                frappe.log_error(f"Error fetching manager details: {str(e)}", "Reporting Chain Error")
                return emp

        # Build chain from logged-in employee upwards
        chain = get_manager_chain(employee)
        
        return {
            "success": True,
            "message": _("Employee reporting chain fetched successfully"),
            "data": chain
        }
        
    except Exception as e:
        frappe.log_error(f"Error in get_my_reporting_chain: {str(e)}", "Reporting Chain API Error")
        return {
            "success": False,
            "message": _("An error occurred while fetching the reporting chain. Please try again.")
        }


@frappe.whitelist()
def get_my_team():
    """
    Returns the logged-in employee with their direct and indirect reports.
    """
    try:
        # Find employee linked to logged-in user
        user_id = frappe.session.user
        employee = frappe.db.get_value(
            "Employee",
            {"user_id": user_id, "status": "Active"},
            ["name", "employee_name", "designation", "reports_to", "image", "department"],
            as_dict=True
        )
        
        if not employee:
            return {
                "success": False,
                "message": _("No active employee record found for this user")
            }

        # Recursive function to get team members
        def get_team_members(manager_id, visited_employees=None):
            """
            Build team hierarchy recursively with circular reference protection
            """
            if visited_employees is None:
                visited_employees = set()
            
            # Prevent infinite loops
            if manager_id in visited_employees:
                return []
            
            visited_employees.add(manager_id)
            
            # Get direct reports
            direct_reports = frappe.db.get_all(
                "Employee",
                filters={
                    "reports_to": manager_id, 
                    "status": "Active"
                },
                fields=["name", "employee_name", "designation", "reports_to", "image", "department"]
            )
            
            # For each direct report, get their team recursively
            for report in direct_reports:
                team_members = get_team_members(report["name"], visited_employees.copy())
                if team_members:
                    report["children"] = team_members
            
            return direct_reports

        # Get the current employee's team
        team_members = get_team_members(employee["name"])
        
        # Add team members to current employee
        if team_members:
            employee["children"] = team_members
        
        return {
            "success": True,
            "message": _("Employee team fetched successfully"),
            "data": employee
        }
        
    except Exception as e:
        frappe.log_error(f"Error in get_my_team: {str(e)}", "Team API Error")
        return {
            "success": False,
            "message": _("An error occurred while fetching the team data. Please try again.")
        }


@frappe.whitelist()
def get_department_hierarchy(department=None):
    """
    Returns the organizational hierarchy for a specific department or all departments.
    """
    try:
        user_id = frappe.session.user
        
        # If no department specified, get the user's department
        if not department:
            employee = frappe.db.get_value(
                "Employee",
                {"user_id": user_id, "status": "Active"},
                ["department"],
                as_dict=True
            )
            if employee:
                department = employee.get("department")
        
        if not department:
            return {
                "success": False,
                "message": _("No department specified and user has no department assigned")
            }

        # Get all employees in the department
        employees = frappe.db.get_all(
            "Employee",
            filters={"department": department, "status": "Active"},
            fields=["name", "employee_name", "designation", "reports_to", "image", "department"],
            order_by="employee_name"
        )
        
        if not employees:
            return {
                "success": False,
                "message": _("No active employees found in this department")
            }

        # Build hierarchy
        def build_hierarchy(employees_list):
            """
            Build department hierarchy from flat employee list
            """
            employee_dict = {emp["name"]: emp for emp in employees_list}
            root_employees = []
            
            for emp in employees_list:
                emp["children"] = []
                
                # If reports_to is not in this department or doesn't exist, it's a root node
                if not emp.get("reports_to") or emp["reports_to"] not in employee_dict:
                    root_employees.append(emp)
                else:
                    # Add as child to manager
                    manager = employee_dict[emp["reports_to"]]
                    if "children" not in manager:
                        manager["children"] = []
                    manager["children"].append(emp)
            
            return root_employees

        hierarchy = build_hierarchy(employees)
        
        return {
            "success": True,
            "message": _("Department hierarchy fetched successfully"),
            "data": {
                "department": department,
                "hierarchy": hierarchy,
                "total_employees": len(employees)
            }
        }
        
    except Exception as e:
        frappe.log_error(f"Error in get_department_hierarchy: {str(e)}", "Department Hierarchy API Error")
        return {
            "success": False,
            "message": _("An error occurred while fetching the department hierarchy. Please try again.")
        }


@frappe.whitelist(allow_guest=False)
def get_leave_balance():
    """Simplified leave balance calculation without fiscal year dependencies"""
    try:
        user_email = frappe.session.user
        
        if user_email == "Guest":
            frappe.throw(_("Authentication required"), frappe.AuthenticationError)
        
        if not is_employee_user(user_email):
            frappe.throw(_("Employee access required"), frappe.PermissionError)
        
        employee = get_employee_from_user(user_email)
        if not employee:
            frappe.throw(_("No employee record found for this user"))
        
        employee_id = employee["name"]
        employee_name = employee.get("employee_name", "")
        
        from frappe.utils import today, getdate
        current_date = today()
        current_year = getdate().year
        
        # Use current calendar year as default period
        year_start = f"{current_year}-01-01"
        year_end = f"{current_year}-12-31"
        
        # Get leave types
        leave_type_fields = frappe.db.get_table_columns("Leave Type")
        lt_filters = {}
        
        if "is_active" in leave_type_fields:
            lt_filters["is_active"] = 1
        elif "disabled" in leave_type_fields:
            lt_filters["disabled"] = 0
        
        # Build dynamic field list
        lt_fields = ["name", "leave_type_name"]
        optional_fields = ["is_lwp", "max_leaves_allowed", "allow_negative", "is_carry_forward"]
        for field in optional_fields:
            if field in leave_type_fields:
                lt_fields.append(field)
        
        leave_types = frappe.get_all("Leave Type",
            filters=lt_filters,
            fields=lt_fields,
            order_by="leave_type_name"
        )
        
        formatted_balances = []
        
        for idx, lt in enumerate(leave_types):
            try:
                is_lwp = lt.get("is_lwp", 0)
                allow_negative = lt.get("allow_negative", 0)
                max_allowed = lt.get("max_leaves_allowed", 0)
                
                balance = 0
                allocated = 0
                taken = 0
                leaves_pending_approval = 0
                opening_balance = 0
                
                if is_lwp:
                    # LWP Calculation - Simple approach
                    # Just count approved LWP days in current year
                    lwp_taken = frappe.db.sql("""
                        SELECT COALESCE(SUM(
                            CASE 
                                WHEN total_leave_days IS NOT NULL THEN total_leave_days
                                ELSE DATEDIFF(to_date, from_date) + 1
                            END
                        ), 0) as total
                        FROM `tabLeave Application`
                        WHERE employee = %s 
                        AND leave_type = %s
                        AND status = 'Approved'
                        AND docstatus = 1
                        AND YEAR(from_date) = %s
                    """, (employee_id, lt['name'], current_year))
                    
                    taken = lwp_taken[0][0] if lwp_taken and lwp_taken[0] else 0
                    
                    # Count pending LWP
                    lwp_pending = frappe.db.sql("""
                        SELECT COALESCE(SUM(
                            CASE 
                                WHEN total_leave_days IS NOT NULL THEN total_leave_days
                                ELSE DATEDIFF(to_date, from_date) + 1
                            END
                        ), 0) as total
                        FROM `tabLeave Application`
                        WHERE employee = %s 
                        AND leave_type = %s
                        AND status IN ('Open', 'Submitted')
                        AND docstatus IN (0, 1)
                        AND YEAR(from_date) = %s
                    """, (employee_id, lt['name'], current_year))
                    
                    leaves_pending_approval = lwp_pending[0][0] if lwp_pending and lwp_pending[0] else 0
                    
                    # For LWP display
                    if max_allowed > 0:
                        allocated = max_allowed
                        balance = max_allowed - taken
                        opening_balance = max_allowed
                    else:
                        allocated = 999  # Unlimited display
                        balance = 999 - taken if taken < 999 else 0
                        opening_balance = 999
                
                else:
                    # Regular Leave Types - Find ANY active allocation
                    allocation = frappe.db.sql("""
                        SELECT total_leaves_allocated, from_date, to_date
                        FROM `tabLeave Allocation`
                        WHERE employee = %s 
                        AND leave_type = %s
                        AND docstatus = 1
                        AND (
                            (from_date <= %s AND to_date >= %s) OR
                            (YEAR(from_date) = %s OR YEAR(to_date) = %s)
                        )
                        ORDER BY to_date DESC
                        LIMIT 1
                    """, (employee_id, lt['name'], current_date, current_date, current_year, current_year), as_dict=True)
                    
                    if allocation:
                        alloc_data = allocation[0]
                        allocated = alloc_data.get('total_leaves_allocated', 0) or 0
                        from_date = alloc_data.get('from_date')
                        to_date = alloc_data.get('to_date')
                        opening_balance = allocated
                        
                        # Count taken leaves within allocation period
                        taken_leaves = frappe.db.sql("""
                            SELECT COALESCE(SUM(
                                CASE 
                                    WHEN total_leave_days IS NOT NULL THEN total_leave_days
                                    ELSE DATEDIFF(to_date, from_date) + 1
                                END
                            ), 0) as total
                            FROM `tabLeave Application`
                            WHERE employee = %s 
                            AND leave_type = %s
                            AND status = 'Approved'
                            AND docstatus = 1
                            AND from_date >= %s
                            AND to_date <= %s
                        """, (employee_id, lt['name'], from_date, to_date))
                        
                        taken = taken_leaves[0][0] if taken_leaves and taken_leaves[0] else 0
                        
                        # Count pending leaves
                        pending_leaves = frappe.db.sql("""
                            SELECT COALESCE(SUM(
                                CASE 
                                    WHEN total_leave_days IS NOT NULL THEN total_leave_days
                                    ELSE DATEDIFF(to_date, from_date) + 1
                                END
                            ), 0) as total
                            FROM `tabLeave Application`
                            WHERE employee = %s 
                            AND leave_type = %s
                            AND status IN ('Open', 'Submitted')
                            AND docstatus IN (0, 1)
                            AND from_date >= %s
                            AND to_date <= %s
                        """, (employee_id, lt['name'], from_date, to_date))
                        
                        leaves_pending_approval = pending_leaves[0][0] if pending_leaves and pending_leaves[0] else 0
                        
                        # Calculate balance
                        balance = allocated - taken
                    
                    else:
                        # No allocation found
                        allocated = 0
                        taken = 0
                        balance = 0
                        leaves_pending_approval = 0
                        opening_balance = 0
                
                # Ensure non-negative values unless explicitly allowed
                if not allow_negative:
                    balance = max(0, balance)
                
                formatted_balances.append({
                    "closing_balance": balance,
                    "employee": employee_id,
                    "employee_name": employee_name,
                    "indent": idx + 1,
                    "leaves_allocated": allocated,
                    "leaves_expired": 0,
                    "leaves_taken": taken,
                    "opening_balance": opening_balance,
                    "leave_type": lt['leave_type_name'],
                    "total_leaves": allocated,
                    "leaves_pending_approval": leaves_pending_approval,
                    "remaining_leaves": balance,
                    "expired_leaves": 0,
                    "is_lwp": is_lwp,
                    "allow_negative": allow_negative,
                    "max_leaves_allowed": max_allowed
                })
                
            except Exception as e:
                frappe.log_error(f"Error processing {lt.get('leave_type_name', 'Unknown')}: {str(e)}")
                # Add zero entry for failed calculations
                formatted_balances.append({
                    "closing_balance": 0,
                    "employee": employee_id,
                    "employee_name": employee_name,
                    "indent": idx + 1,
                    "leaves_allocated": 0,
                    "leaves_expired": 0,
                    "leaves_taken": 0,
                    "opening_balance": 0,
                    "leave_type": lt.get('leave_type_name', 'Unknown'),
                    "total_leaves": 0,
                    "leaves_pending_approval": 0,
                    "remaining_leaves": 0,
                    "expired_leaves": 0,
                    "is_lwp": lt.get("is_lwp", 0),
                    "allow_negative": lt.get("allow_negative", 0),
                    "max_leaves_allowed": lt.get("max_leaves_allowed", 0),
                    "error": str(e)
                })
                continue

        return {
            "success": True,
            "employee": employee_id,
            "employee_name": employee_name,
            "leave_balance": formatted_balances,
            "calculation_year": current_year,
            "calculation_method": "calendar_year"
        }
        
    except frappe.AuthenticationError:
        frappe.local.response.http_status_code = 401
        return {"success": False, "message": "Authentication required"}
    except frappe.PermissionError:
        frappe.local.response.http_status_code = 403
        return {"success": False, "message": "Access denied"}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Simple Leave Balance API Error")
        frappe.local.response.http_status_code = 500
        return {"success": False, "message": str(e)}

# Debug function to help troubleshoot specific leave balance issues
@frappe.whitelist(allow_guest=False)
def debug_leave_balance_detailed(leave_type=None):
    """Detailed debugging for leave balance calculation"""
    try:
        user_email = frappe.session.user
        employee = get_employee_from_user(user_email)
        
        if not employee:
            return {"success": False, "message": "No employee found"}
        
        employee_id = employee["name"]
        
        from frappe.utils import today, get_fiscal_year, getdate
        
        debug_data = {
            "employee_id": employee_id,
            "employee_name": employee.get("employee_name"),
            "current_date": today(),
            "fiscal_year_info": {},
            "leave_types": [],
            "allocations": [],
            "applications": []
        }
        
        # Get fiscal year info
        try:
            fiscal_year = get_fiscal_year(today())
            debug_data["fiscal_year_info"] = {
                "fiscal_year": fiscal_year[0],
                "year_start": str(fiscal_year[1]),
                "year_end": str(fiscal_year[2])
            }
        except:
            current_year = getdate().year
            debug_data["fiscal_year_info"] = {
                "fiscal_year": f"{current_year}",
                "year_start": f"{current_year}-01-01",
                "year_end": f"{current_year}-12-31"
            }
        
        # Get leave types
        lt_filters = {}
        if leave_type:
            lt_filters["name"] = leave_type
        
        leave_types = frappe.get_all("Leave Type",
            filters=lt_filters,
            fields=["name", "leave_type_name", "is_lwp", "max_leaves_allowed", "allow_negative"],
            order_by="leave_type_name"
        )
        debug_data["leave_types"] = leave_types
        
        # Get allocations
        allocations = frappe.get_all("Leave Allocation",
            filters={"employee": employee_id, "docstatus": 1},
            fields=["name", "leave_type", "total_leaves_allocated", "from_date", "to_date", "docstatus"],
            order_by="creation desc"
        )
        debug_data["allocations"] = allocations
        
        # Get applications
        applications = frappe.get_all("Leave Application",
            filters={"employee": employee_id},
            fields=["name", "leave_type", "from_date", "to_date", "total_leave_days", "status", "docstatus"],
            order_by="creation desc",
            limit=20
        )
        debug_data["applications"] = applications
        
        return {"success": True, "debug_data": debug_data}
        
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Debug Leave Balance Error")
        return {"success": False, "message": str(e), "traceback": frappe.get_traceback()}



@frappe.whitelist(allow_guest=False)
def validate_leave_application(leave_type, from_date, to_date, half_day=0, half_day_date=None, reason=None):
    """
    Validate leave application before submission
    Returns validation results with errors, warnings, and additional info
    """
    try:
        user_email = frappe.session.user
        
        if user_email == "Guest":
            return {
                "success": False, 
                "message": "Authentication required",
                "validation": {"valid": False, "errors": ["Authentication required"], "warnings": []}
            }
        
        if not is_employee_user(user_email):
            return {
                "success": False,
                "message": "Employee access required",
                "validation": {"valid": False, "errors": ["Employee access required"], "warnings": []}
            }
        
        employee = get_employee_from_user(user_email)
        if not employee:
            return {
                "success": False,
                "message": "No employee record found",
                "validation": {"valid": False, "errors": ["No employee record found"], "warnings": []}
            }
        
        employee_data = employee
        errors = []
        warnings = []
        info = []
        
        # Create a temporary leave application for validation without saving
        temp_leave_app = frappe.new_doc("Leave Application")
        temp_leave_app.employee = employee_data["name"]
        temp_leave_app.employee_name = employee_data.get("employee_name", "")
        temp_leave_app.leave_type = leave_type
        temp_leave_app.from_date = from_date
        temp_leave_app.to_date = to_date
        temp_leave_app.half_day = int(half_day) if half_day else 0
        temp_leave_app.reason = reason or ""
        temp_leave_app.company = employee_data.get("company", "")
        temp_leave_app.department = employee_data.get("department", "")
        temp_leave_app.status = "Open"
        
        if half_day_date:
            temp_leave_app.half_day_date = half_day_date
        
        # Set name to avoid issues during validation
        temp_leave_app.name = "temp_validation_" + frappe.generate_hash(length=8)
        
        try:
            # 1. Validate dates
            temp_leave_app.validate_dates()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Date validation error: {str(e)}")
        
        try:
            # 2. Calculate leave days
            from hrms.hr.doctype.leave_application.leave_application import get_number_of_leave_days
            
            leave_days = get_number_of_leave_days(
                employee_data["name"],
                leave_type,
                from_date,
                to_date,
                int(half_day) if half_day else 0,
                half_day_date
            )
            
            if leave_days <= 0:
                errors.append("The selected dates are holidays. No leave application needed.")
            else:
                info.append(f"Total leave days: {leave_days}")
                temp_leave_app.total_leave_days = leave_days
                
        except Exception as e:
            errors.append(f"Error calculating leave days: {str(e)}")
            
        try:
            # 3. Validate leave balance
            temp_leave_app.validate_balance_leaves()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            if "Insufficient leave balance" in error_msg:
                errors.append(error_msg)
            else:
                warnings.append(error_msg)
        except Exception as e:
            warnings.append(f"Balance validation warning: {str(e)}")
        
        try:
            # 4. Check for overlapping leaves
            temp_leave_app.validate_leave_overlap()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Overlap validation error: {str(e)}")
        
        try:
            # 5. Validate maximum continuous days
            temp_leave_app.validate_max_days()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Max days validation error: {str(e)}")
        
        try:
            # 6. Check attendance records
            temp_leave_app.validate_attendance()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Attendance validation error: {str(e)}")
        
        try:
            # 7. Check for block dates (warnings only)
            from hrms.hr.doctype.leave_block_list.leave_block_list import get_applicable_block_dates
            
            block_dates = get_applicable_block_dates(
                from_date, 
                to_date, 
                employee_data["name"], 
                employee_data.get("company", ""),
                leave_type=leave_type
            )
            
            if block_dates:
                block_date_list = [frappe.utils.formatdate(bd.block_date) + ": " + bd.reason for bd in block_dates]
                warnings.append(f"Leave application contains block dates: {', '.join(block_date_list)}")
                
        except Exception as e:
            warnings.append(f"Block date check warning: {str(e)}")
        
        try:
            # 8. Check salary processing
            temp_leave_app.validate_salary_processed_days()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            warnings.append(f"Salary processing check: {str(e)}")
        
        try:
            # 9. Validate optional leave (if applicable)
            leave_type_doc = frappe.get_doc("Leave Type", leave_type)
            if leave_type_doc.is_optional_leave:
                temp_leave_app.validate_optional_leave()
                
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Optional leave validation error: {str(e)}")
        
        try:
            # 10. Check applicable after condition
            temp_leave_app.validate_applicable_after()
            
        except frappe.ValidationError as e:
            error_msg = str(e).replace("ValidationError: ", "")
            errors.append(error_msg)
        except Exception as e:
            errors.append(f"Applicable after validation error: {str(e)}")
        
        # Additional information
        try:
            # Get leave balance
            from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on
            
            current_balance = get_leave_balance_on(
                employee_data["name"],
                leave_type,
                from_date,
                consider_all_leaves_in_the_allocation_period=True
            )
            
            if current_balance is not None:
                info.append(f"Current leave balance: {current_balance}")
                
        except Exception as e:
            info.append("Could not fetch current balance")
        
        try:
            # Get leave approver
            from hrms.hr.doctype.leave_application.leave_application import get_leave_approver
            
            approver = get_leave_approver(employee_data["name"])
            if approver:
                approver_name = frappe.get_value("User", approver, "full_name") or approver
                info.append(f"Leave approver: {approver_name}")
            else:
                warnings.append("No leave approver found. Please contact HR.")
                
        except Exception as e:
            warnings.append("Could not determine leave approver")
        
        # Check if leave type allows negative balance
        try:
            leave_type_doc = frappe.get_doc("Leave Type", leave_type)
            if leave_type_doc.allow_negative:
                info.append("This leave type allows negative balance")
            
            if leave_type_doc.is_lwp:
                info.append("This is Leave Without Pay")
                
            if leave_type_doc.max_continuous_days_allowed:
                info.append(f"Maximum continuous days allowed: {leave_type_doc.max_continuous_days_allowed}")
                
        except Exception:
            pass
        
        # Determine if validation passed
        is_valid = len(errors) == 0
        
        return {
            "success": True,
            "validation": {
                "valid": is_valid,
                "errors": errors,
                "warnings": warnings,
                "info": info,
                "leave_days": getattr(temp_leave_app, 'total_leave_days', 0)
            }
        }
        
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Leave Validation API Error")
        return {
            "success": False,
            "message": f"Validation error: {str(e)}",
            "validation": {
                "valid": False,
                "errors": [f"System error: {str(e)}"],
                "warnings": [],
                "info": []
            }
        }

@frappe.whitelist(allow_guest=False)
def quick_leave_validation(leave_type, from_date, to_date, half_day=0):
    """
    Quick validation for leave application - basic checks only
    Used for real-time validation in UI forms
    """
    try:
        user_email = frappe.session.user
        
        if not is_employee_user(user_email):
            return {"success": False, "message": "Employee access required"}
        
        employee = get_employee_from_user(user_email)
        if not employee:
            return {"success": False, "message": "No employee record found"}
        
        issues = []
        
        # Basic date validation
        from_date_obj = frappe.utils.getdate(from_date)
        to_date_obj = frappe.utils.getdate(to_date)
        
        if to_date_obj < from_date_obj:
            issues.append("To date cannot be before from date")
        
        # Check if leave type exists and is active
        leave_type_doc = frappe.get_value("Leave Type", leave_type, 
            ["is_active", "allow_negative", "is_lwp", "max_leaves_allowed"], as_dict=True)
        
        if not leave_type_doc:
            issues.append("Invalid leave type")
        elif not leave_type_doc.get("is_active", 1):
            issues.append("Selected leave type is not active")
        
        # Quick balance check (if not LWP)
        if leave_type_doc and not leave_type_doc.get("is_lwp"):
            try:
                from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on
                
                balance = get_leave_balance_on(
                    employee["name"],
                    leave_type,
                    from_date,
                    consider_all_leaves_in_the_allocation_period=True
                )
                
                # Calculate requested days
                from hrms.hr.doctype.leave_application.leave_application import get_number_of_leave_days
                
                requested_days = get_number_of_leave_days(
                    employee["name"],
                    leave_type,
                    from_date,
                    to_date,
                    int(half_day) if half_day else 0
                )
                
                if balance < requested_days and not leave_type_doc.get("allow_negative"):
                    issues.append(f"Insufficient balance. Available: {balance}, Requested: {requested_days}")
                
            except Exception:
                issues.append("Could not verify leave balance")
        
        return {
            "success": True,
            "valid": len(issues) == 0,
            "issues": issues
        }
        
    except Exception as e:
        return {
            "success": False, 
            "message": f"Quick validation error: {str(e)}"
        }


@frappe.whitelist(allow_guest=False)
def cancel_leave_application(leave_application):
    """
    Cancel a pending leave application.
    """
    try:
        user_email = frappe.session.user

        # Get employee linked with this user
        employee = frappe.get_all(
            "Employee",
            filters={"user_id": user_email},
            fields=["name"],
            ignore_permissions=True
        )

        if not employee:
            return {"success": False, "message": _("No employee record found")}

        employee_id = employee[0].name

        # Fetch leave application
        leave_doc = frappe.get_doc("Leave Application", leave_application)

        # Ensure ownership
        if leave_doc.employee != employee_id:
            return {"success": False, "message": _("Access denied")}

        # Check if leave is cancellable
        if leave_doc.status not in ["Open", "Applied"]:
            return {"success": False, "message": _("Only pending applications can be cancelled")}

        # Update status
        leave_doc.status = "Cancelled"
        leave_doc.save(ignore_permissions=True)
        frappe.db.commit()

        return {"success": True, "message": _("Leave application cancelled successfully")}

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Cancel Leave API Error")
        return {"success": False, "message": _("Error cancelling leave application")}
      
  