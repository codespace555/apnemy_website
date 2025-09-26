# Add these imports at the top of your API file (usually api.py)

# Add this at the top of your auth.py file
import frappe
from frappe import _
from frappe.utils import (
    random_string ,
    now_datetime ,
    add_to_date,
    get_datetime,
    time_diff_in_hours
)
import re

@frappe.whitelist(allow_guest=True)
def validate_reset_key(key):
    """Validate password reset key"""
    try:
        frappe.logger().info(f"Validating reset key: {key[:8]}...")  # Log first 8 chars for debugging
        
        if not key:
            return {
                "success": False,
                "message": _("Reset key is required"),
                "valid": False
            }
        
        # Clean the key - remove any whitespace
        key = key.strip()
        
        if not key:
            return {
                "success": False,
                "message": _("Reset key is required"),
                "valid": False
            }
        
        # Find user with this reset key
        user_email = frappe.db.get_value("User", {"reset_password_key": key}, "name")
        
        frappe.logger().info(f"Found user for reset key: {user_email}")
        
        if not user_email:
            return {
                "success": False,
                "message": _("Invalid or expired reset link"),
                "valid": False
            }
        
        user = frappe.get_doc("User", user_email)
        
        # Check if user is still enabled
        if user.enabled == 0:
            return {
                "success": False,
                "message": _("Account is disabled"),
                "valid": False
            }
        
        # Check if key has expired (1 hour)
        if user.last_password_reset_date:
            reset_time = get_datetime(user.last_password_reset_date)
            current_time = now_datetime()
            time_diff = current_time - reset_time
            
            frappe.logger().info(f"Time difference: {time_diff.total_seconds()} seconds")
            
            # If more than 1 hour has passed
            if time_diff.total_seconds() > 3600:
                # Clear the expired key - use None instead of empty string for datetime fields
                user.db_set("reset_password_key", None)
                user.db_set("last_password_reset_date", None)
                frappe.db.commit()
                
                return {
                    "success": False,
                    "message": _("Reset link has expired. Please request a new one."),
                    "valid": False
                }
        
        frappe.logger().info(f"Reset key validation successful for user: {user_email}")
        
        return {
            "success": True,
            "message": _("Reset key is valid"),
            "valid": True,
            "email": user_email
        }
        
    except Exception as e:
        frappe.logger().error(f"Reset key validation error: {str(e)}")
        frappe.log_error(frappe.get_traceback(), "Reset Key Validation Error")
        return {
            "success": False,
            "message": _("Error validating reset key"),
            "valid": False
        }


@frappe.whitelist(allow_guest=True)
def update_password(key, new_password):
    """Update password using reset key"""
    try:
        # Validate the key first
        validation_result = validate_reset_key(key)
        
        if not validation_result.get("valid"):
            return validation_result
        
        user_email = validation_result.get("email")
        user = frappe.get_doc("User", user_email)
        
        # Validate password strength
        if len(new_password) < 8:
            return {
                "success": False,
                "message": _("Password must be at least 8 characters long")
            }
        
        # Additional password validation
        if not re.search(r"[A-Z]", new_password):
            return {
                "success": False,
                "message": _("Password must contain at least one uppercase letter")
            }
        
        if not re.search(r"[a-z]", new_password):
            return {
                "success": False,
                "message": _("Password must contain at least one lowercase letter")
            }
        
        if not re.search(r"\d", new_password):
            return {
                "success": False,
                "message": _("Password must contain at least one number")
            }
        
        # Update password
        user.new_password = new_password
        user.save(ignore_permissions=True)
        
        # Clear the reset key and timestamp - use None instead of empty string
        user.db_set("reset_password_key", None)
        user.db_set("last_password_reset_date", None)
        frappe.db.commit()
        
        # Log successful password reset
        frappe.logger().info(f"Password successfully reset for user: {user_email}")
        
        return {
            "success": True,
            "message": _("Password has been reset successfully")
        }
        
    except frappe.AuthenticationError:
        return {
            "success": False,
            "message": _("Invalid current password")
        }
    except frappe.ValidationError as e:
        return {
            "success": False,
            "message": str(e)
        }
    except Exception as e:
        frappe.logger().error(f"Password update error: {str(e)}")
        frappe.log_error(frappe.get_traceback(), "Password Update Error")
        return {
            "success": False,
            "message": _("Error updating password. Please try again.")
        }


# Alternative approach - if you want to completely remove the fields instead of setting to None
@frappe.whitelist(allow_guest=True) 
def clear_reset_key_alternative(user_email):
    """Alternative method to clear reset key fields"""
    try:
        # Method 1: Direct SQL update
        frappe.db.sql("""
            UPDATE `tabUser` 
            SET reset_password_key = NULL, last_password_reset_date = NULL 
            WHERE name = %s
        """, user_email)
        frappe.db.commit()
        
        # Method 2: Using frappe.db.set_value with None
        frappe.db.set_value("User", user_email, {
            "reset_password_key": None,
            "last_password_reset_date": None
        })
        frappe.db.commit()
        
        return {"success": True}
        
    except Exception as e:
        frappe.logger().error(f"Error clearing reset key: {str(e)}")
        return {"success": False, "error": str(e)}


# Also update the reset_password function to handle datetime properly
@frappe.whitelist(allow_guest=True)
def reset_password(email):
    """Reset password with custom email template"""
    try:
        # Validate email format
       
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return {
                "success": False,
                "message": _("Please enter a valid email address")
            }
        
        # Check if user exists
        if not frappe.db.exists("User", email):
            return {
                "success": False, 
                "message": _("No account found with this email address")
            }
        
        user = frappe.get_doc("User", email)
        
        # Check if user is enabled
        if user.enabled == 0:
            return {
                "success": False,
                "message": _("Account is disabled. Please contact administrator.")
            }
        
        # Check if user is a system user (prevent reset for Administrator, etc.)
        if user.name in ['Administrator', 'Guest']:
            return {
                "success": False,
                "message": _("Cannot reset password for this account")
            }
        
       
        if user.last_password_reset_date:
            hours_diff = time_diff_in_hours(now_datetime(), user.last_password_reset_date)
            if hours_diff < 0.1:  # 6 minutes cooldown
                return {
                    "success": False,
                    "message": _("Please wait a few minutes before requesting another reset.")
                }
        
        # Generate secure reset key
      
        reset_key = random_string(32)
        
        frappe.logger().info(f"Generated reset key for {email}: {reset_key[:8]}...")
        
        # Set reset key with current timestamp (not empty string)
        current_time = now_datetime()
        user.db_set("reset_password_key", reset_key)
        user.db_set("last_reset_password_key_generated_on", current_time)  # Use actual datetime
        frappe.db.commit()
        
        # Verify the key was saved
        saved_key = frappe.db.get_value("User", email, "reset_password_key")
        saved_date = frappe.db.get_value("User", email, "last_password_reset_date")
        frappe.logger().info(f"Saved reset key verification: {saved_key[:8] if saved_key else 'None'}")
        frappe.logger().info(f"Saved reset date: {saved_date}")
        
        # Get app settings from Website Settings
        try:
            website_settings = frappe.get_single("Website Settings")
            app_name = getattr(website_settings, 'app_name', None) or "Apnemy Technologies"
            app_url = getattr(website_settings, 'app_url', None) or "http://localhost:3000"
            support_email = getattr(website_settings, 'footer_address', None) or "support@apnemy.com"
        except:
            app_name = "Apnemy Technologies"
            app_url = "http://localhost:3000"
            support_email = "support@apnemy.com"
        
        # Build the reset URL
        reset_url = f"{app_url}/reset-password?key={reset_key}"
        frappe.logger().info(f"Generated reset URL: {reset_url}")
        
        # Send custom email
        send_custom_password_reset_email(
            email=email,
            user_name=user.full_name or user.first_name or email,
            reset_url=reset_url,
            app_name=app_name,
            support_email=support_email,
            expiry_hours=1
        )
        
        # Log the attempt
        frappe.logger().info(f"Password reset requested for user: {email}")
        
        return {
            "success": True,
            "message": _("Password reset instructions have been sent to your email address")
        }
        
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Password Reset Error")
        frappe.logger().error(f"Password reset error for {email}: {str(e)}")
        return {
            "success": False,
            "message": _("Unable to send password reset email. Please try again later.")
        }




@frappe.whitelist(allow_guest=True)
def debug_user_reset_data(email):
    """Temporary debug function - remove after testing"""
    try:
        user = frappe.get_doc("User", email)
        return {
            "email": user.name,
            "reset_key": user.reset_password_key[:8] + "..." if user.reset_password_key else None,
            "reset_date": str(user.last_password_reset_date),
            "enabled": user.enabled,
            "key_length": len(user.reset_password_key) if user.reset_password_key else 0
        }
    except Exception as e:
        return {"error": str(e)}




def send_custom_password_reset_email(email, user_name, reset_url, app_name, support_email, expiry_hours=1):
    """Send custom branded password reset email"""
    
    # Email subject
    subject = f"Reset Your {app_name} Password"
    
    # HTML email template
    html_message = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{subject}</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0; background-color: #f8f9fa; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #2E7D32 0%, #388E3C 100%); color: white; padding: 30px 20px; text-align: center; border-radius: 8px 8px 0 0; }}
            .content {{ background: white; padding: 30px; border: 1px solid #e0e0e0; border-top: none; }}
            .button {{ display: inline-block; background: #2E7D32; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; font-weight: bold; margin: 20px 0; }}
            .button:hover {{ background: #1B5E20; }}
            .footer {{ background: #f5f5f5; padding: 20px; text-align: center; font-size: 12px; color: #666; border-radius: 0 0 8px 8px; }}
            .warning {{ background: #fff3cd; border: 1px solid #ffeaa7; padding: 15px; border-radius: 5px; margin: 20px 0; }}
            .security-tips {{ background: #e8f5e8; border: 1px solid #c8e6c9; padding: 15px; border-radius: 5px; margin: 20px 0; }}
            .url-box {{ word-break: break-all; background: #f5f5f5; padding: 10px; border-radius: 5px; font-family: monospace; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1 style="margin: 0; font-size: 28px;">{app_name}</h1>
                <p style="margin: 10px 0 0 0; opacity: 0.9;">Password Reset Request</p>
            </div>
            
            <div class="content">
                <h2 style="color: #333; margin-top: 0;">Hello {user_name},</h2>
                
                <p>We received a request to reset the password for your {app_name} account associated with <strong>{email}</strong>.</p>
                
                <p>If you made this request, click the button below to reset your password:</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_url}" class="button" style="color: white; text-decoration: none;">Reset My Password</a>
                </div>
                
                <p>Or copy and paste this link in your browser:</p>
                <div class="url-box">
                    {reset_url}
                </div>
                
                <div class="warning">
                    <strong>⚠️ Important:</strong> This link will expire in {expiry_hours} hour(s) for your security.
                </div>
                
                <div class="security-tips">
                    <strong>🔒 Security Tips:</strong>
                    <ul style="margin: 10px 0; padding-left: 20px;">
                        <li>Never share this link with anyone</li>
                        <li>Choose a strong, unique password</li>
                        <li>Consider using a password manager</li>
                        <li>Enable two-factor authentication if available</li>
                    </ul>
                </div>
                
                <p><strong>Didn't request this reset?</strong><br>
                If you didn't request a password reset, you can safely ignore this email. Your password will remain unchanged. However, you may want to review your account security.</p>
                
                <p style="margin-bottom: 0;">Best regards,<br>
                <strong>The {app_name} Team</strong></p>
            </div>
            
            <div class="footer">
                <p style="margin: 5px 0;">This email was sent to {email} because a password reset was requested for your {app_name} account.</p>
                <p style="margin: 5px 0;">If you need help, contact us at <a href="mailto:{support_email}" style="color: #2E7D32;">{support_email}</a></p>
                <p style="margin: 5px 0;">&copy; 2024 {app_name}. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Plain text version for email clients that don't support HTML
    text_message = f"""
Password Reset Request - {app_name}

Hello {user_name},

We received a request to reset the password for your {app_name} account ({email}).

If you made this request, click or copy the following link to reset your password:
{reset_url}

This link will expire in {expiry_hours} hour(s) for your security.

If you didn't request this reset, you can safely ignore this email.

For help, contact us at {support_email}

Best regards,
The {app_name} Team
"""
    
    try:
        # Send the email
        frappe.sendmail(
            recipients=[email],
            subject=subject,
            message=html_message,
            as_markdown=False,
            delayed=False,
            retry=3
        )
        
        # Log successful email send
        frappe.logger().info(f"Password reset email sent successfully to: {email}")
        
    except Exception as e:
        frappe.log_error(f"Failed to send password reset email to {email}: {str(e)}", "Email Send Error")
        raise e

  