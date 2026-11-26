import os
import re
import sys
from datetime import datetime
from flask import Blueprint, Flask, render_template, request, jsonify
from dotenv import load_dotenv
import pymysql

from db import init_db, get_connection, get_settings, get_settings_rows, DEFAULT_SETTINGS, parse_bool_setting
from dob_facts import get_dob_fact, get_dob_details


def normalize_phone_for_dup(phone_str):
    """Normalizes a phone number string for duplicate comparison."""
    raw = (phone_str or "").strip()
    if not raw:
        return ""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if digits else raw.lower()


ALLOWED_CREATE_CONTACT_FIELDS = {
    "first_name",
    "last_name",
    "phone_number",
    "email",
    "date_of_birth",
    "category",
    "notes",
}

ALLOWED_UPDATE_CONTACT_FIELDS = ALLOWED_CREATE_CONTACT_FIELDS | {"id", "created_at"}


def validate_known_fields(payload, allowed_fields, label="field"):
    """Returns (error_message, unknown_fields) if any unrecognized keys exist in payload."""
    if not hasattr(payload, "keys"):
        return None, []
    unknown = sorted([k for k in payload.keys() if k not in allowed_fields])
    if not unknown:
        return None, []
    return f"Unknown {label}(s): {', '.join(unknown)}.", unknown


def validate_required_contact_fields(first_name, last_name, phone_number):
    """Returns (error_message, missing_fields) if any required contact fields are missing."""
    missing_labels = []
    missing_keys = []
    if not first_name:
        missing_labels.append("first name")
        missing_keys.append("first_name")
    if not last_name:
        missing_labels.append("last name")
        missing_keys.append("last_name")
    if not phone_number:
        missing_labels.append("phone number")
        missing_keys.append("phone_number")

    if not missing_labels:
        return None, []

    if len(missing_labels) == 1:
        msg = f"{missing_labels[0].capitalize()} is required."
    elif len(missing_labels) == 2:
        msg = f"{missing_labels[0].capitalize()} and {missing_labels[1]} are required."
    else:
        msg = f"{missing_labels[0].capitalize()}, {', '.join(missing_labels[1:-1])}, and {missing_labels[-1]} are required."
    return msg, missing_keys


def find_duplicate_groups(rows, settings=None):
    """Finds duplicate contact groups across configured fields (Name, Phone Number, Email, Date of Birth)."""
    active_settings = dict(DEFAULT_SETTINGS)
    if settings:
        active_settings.update(settings)

    if not active_settings.get("duplicates_enabled", True):
        return {
            "duplicate_group_count": 0,
            "duplicate_contact_ids": [],
            "groups": [],
            "settings": active_settings
        }

    match_name = active_settings.get("duplicates_match_name", True)
    match_phone = active_settings.get("duplicates_match_phone", True)
    match_email = active_settings.get("duplicates_match_email", True)
    match_dob = active_settings.get("duplicates_match_dob", False)

    name_buckets = {}
    phone_buckets = {}
    email_buckets = {}
    dob_buckets = {}

    for row in rows:
        if match_name:
            first = (row.get("first_name") or "").strip()
            last = (row.get("last_name") or "").strip()
            if first and last:
                name_key = f"{first.lower()} {last.lower()}"
                name_buckets.setdefault(name_key, []).append(row)

        if match_phone:
            phone_raw = (row.get("phone_number") or "").strip()
            phone_key = normalize_phone_for_dup(phone_raw)
            if phone_key:
                phone_buckets.setdefault(phone_key, []).append(row)

        if match_email:
            email_raw = (row.get("email") or "").strip()
            if email_raw and email_raw.lower() != "none":
                email_key = email_raw.lower()
                email_buckets.setdefault(email_key, []).append(row)

        if match_dob:
            dob_raw = str(row.get("date_of_birth") or "").strip()
            if dob_raw and dob_raw.lower() != "none":
                dob_buckets.setdefault(dob_raw, []).append(row)

    groups = []
    duplicate_ids = set()

    for key, items in name_buckets.items():
        if len(items) > 1:
            display = f"{items[0].get('last_name')}, {items[0].get('first_name')}"
            groups.append({
                "field": "Name",
                "match_key": key,
                "display_value": display,
                "contacts": items
            })
            for c in items:
                duplicate_ids.add(c["id"])

    for key, items in phone_buckets.items():
        if len(items) > 1:
            groups.append({
                "field": "Phone Number",
                "match_key": key,
                "display_value": items[0].get("phone_number") or key,
                "contacts": items
            })
            for c in items:
                duplicate_ids.add(c["id"])

    for key, items in email_buckets.items():
        if len(items) > 1:
            groups.append({
                "field": "Email",
                "match_key": key,
                "display_value": items[0].get("email") or key,
                "contacts": items
            })
            for c in items:
                duplicate_ids.add(c["id"])

    for key, items in dob_buckets.items():
        if len(items) > 1:
            groups.append({
                "field": "Date of Birth",
                "match_key": key,
                "display_value": str(items[0].get("date_of_birth") or key),
                "contacts": items
            })
            for c in items:
                duplicate_ids.add(c["id"])

    return {
        "duplicate_group_count": len(groups),
        "duplicate_contact_ids": sorted(list(duplicate_ids)),
        "groups": groups,
        "settings": active_settings
    }

env_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path=env_path)

app = Flask(__name__)

# Run database setup and seeding when starting
try:
    init_db()
except Exception as e:
    print(f"\n[WARNING] Could not initialize MySQL database automatically:\n  {e}\n", file=sys.stderr)
    print("Please check your MySQL credentials in the '.env' file.\n", file=sys.stderr)


@app.route("/")
def index():
    """Renders the main phone book page."""
    contacts = []
    error = None
    settings = get_settings()
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM contacts ORDER BY last_name ASC, first_name ASC;")
                contacts = cursor.fetchall()
    except Exception as e:
        error = str(e)
    
    return render_template("index.html", contacts=contacts, db_error=error, settings=settings)


api_v1 = Blueprint("api_v1", __name__)


@api_v1.after_request
def add_v1_header(response):
    response.headers["X-API-Version"] = "v1"
    return response


@api_v1.route("/settings", methods=["GET"])
def get_settings_api():
    """Returns active customer database settings."""
    try:
        settings = get_settings()
        items = get_settings_rows()
        return jsonify({"status": "success", "settings": settings, "items": items})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/settings", methods=["PUT", "POST"])
def update_settings_api():
    """Updates one or more settings in the MySQL settings table."""
    payload = request.get_json(silent=True) or {}
    unknown_msg, unknown_fields = validate_known_fields(payload, set(DEFAULT_SETTINGS.keys()), label="setting")
    if unknown_msg:
        return jsonify({"status": "error", "message": unknown_msg, "unknown_fields": unknown_fields}), 400
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                for key, val in payload.items():
                    str_val = "true" if parse_bool_setting(val) else "false"
                    cursor.execute("""
                        INSERT INTO settings (setting_key, setting_value)
                        VALUES (%s, %s)
                        ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value);
                    """, (key, str_val))
        return jsonify({"status": "success", "settings": get_settings()})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/contacts", methods=["GET"])
def get_contacts():
    """Returns all contacts as JSON for DataTables / AJAX consumers."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM contacts ORDER BY last_name ASC, first_name ASC;")
                rows = cursor.fetchall()
                # Format timestamps and dates for JSON serialization
                for row in rows:
                    if "created_at" in row and row["created_at"]:
                        row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M")
                    if "date_of_birth" in row and row["date_of_birth"]:
                        row["date_of_birth"] = str(row["date_of_birth"])
                return jsonify({"data": rows, "status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/contacts/duplicates", methods=["GET"])
def get_duplicate_contacts():
    """Returns duplicate contact groups across configured fields."""
    try:
        settings = get_settings()
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM contacts ORDER BY last_name ASC, first_name ASC;")
                rows = cursor.fetchall()
                for row in rows:
                    if "created_at" in row and row["created_at"]:
                        row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M")
                    if "date_of_birth" in row and row["date_of_birth"]:
                        row["date_of_birth"] = str(row["date_of_birth"])
                dup_info = find_duplicate_groups(rows, settings=settings)
                return jsonify({"status": "success", **dup_info})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/dob-facts", methods=["GET"])
def get_dob_facts_api():
    """Returns star sign and live web facts for a given date of birth (?dob=YYYY-MM-DD)."""
    dob_str = request.args.get("dob", "").strip()
    if not dob_str:
        return jsonify({"status": "error", "message": "Query parameter 'dob' is required (YYYY-MM-DD)."}), 400
    details = get_dob_details(dob_str)
    if not details:
        return jsonify({"status": "error", "message": "Invalid date format. Expected YYYY-MM-DD."}), 400
    return jsonify({"status": "success", "data": details})


@api_v1.route("/contacts", methods=["POST"])
def add_contact():
    """Adds a new contact to the database."""
    payload = request.get_json(silent=True) or request.form
    unknown_msg, unknown_fields = validate_known_fields(payload, ALLOWED_CREATE_CONTACT_FIELDS)
    if unknown_msg:
        return jsonify({"status": "error", "message": unknown_msg, "unknown_fields": unknown_fields}), 400
    
    first_name = payload.get("first_name", "").strip()
    last_name = payload.get("last_name", "").strip()
    phone_number = payload.get("phone_number", "").strip()
    email = payload.get("email", "").strip()
    date_of_birth = payload.get("date_of_birth", "").strip() or None
    category = payload.get("category", "General").strip() or "General"
    notes = payload.get("notes", "").strip()

    missing_msg, missing_fields = validate_required_contact_fields(first_name, last_name, phone_number)
    if missing_msg:
        return jsonify({"status": "error", "message": missing_msg, "missing_fields": missing_fields}), 400

    if len(first_name) > 100 or len(last_name) > 100:
        return jsonify({"status": "error", "message": "First and last names cannot exceed 100 characters."}), 400

    if len(phone_number) > 50:
        return jsonify({"status": "error", "message": "Phone number cannot exceed 50 characters."}), 400

    if date_of_birth:
        try:
            datetime.strptime(date_of_birth, "%Y-%m-%d")
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid date of birth format. Expected YYYY-MM-DD."}), 400

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                sql = """
                    INSERT INTO contacts (first_name, last_name, phone_number, email, date_of_birth, category, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (first_name, last_name, phone_number, email, date_of_birth, category, notes))
                new_id = cursor.lastrowid
        res_data = {"status": "success", "id": new_id, "message": "Contact added successfully!"}
        dob_details = get_dob_details(date_of_birth)
        if dob_details:
            res_data["dob_details"] = dob_details
            res_data["dob_fact"] = f"🎉 Fun Date Fact: {dob_details['primary_fact']}"
        return jsonify(res_data), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/contacts/<int:contact_id>", methods=["PUT", "POST"])
def update_contact(contact_id):
    """Updates an existing contact in the database."""
    payload = request.get_json(silent=True) or request.form
    unknown_msg, unknown_fields = validate_known_fields(payload, ALLOWED_UPDATE_CONTACT_FIELDS)
    if unknown_msg:
        return jsonify({"status": "error", "message": unknown_msg, "unknown_fields": unknown_fields}), 400
    
    first_name = payload.get("first_name", "").strip()
    last_name = payload.get("last_name", "").strip()
    phone_number = payload.get("phone_number", "").strip()
    email = payload.get("email", "").strip()
    date_of_birth = payload.get("date_of_birth", "").strip() or None
    category = payload.get("category", "General").strip() or "General"
    notes = payload.get("notes", "").strip()

    missing_msg, missing_fields = validate_required_contact_fields(first_name, last_name, phone_number)
    if missing_msg:
        return jsonify({"status": "error", "message": missing_msg, "missing_fields": missing_fields}), 400

    if len(first_name) > 100 or len(last_name) > 100:
        return jsonify({"status": "error", "message": "First and last names cannot exceed 100 characters."}), 400

    if len(phone_number) > 50:
        return jsonify({"status": "error", "message": "Phone number cannot exceed 50 characters."}), 400

    if date_of_birth:
        try:
            datetime.strptime(date_of_birth, "%Y-%m-%d")
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid date of birth format. Expected YYYY-MM-DD."}), 400

    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                sql = """
                    UPDATE contacts
                    SET first_name = %s, last_name = %s, phone_number = %s, email = %s, date_of_birth = %s, category = %s, notes = %s
                    WHERE id = %s
                """
                cursor.execute(sql, (first_name, last_name, phone_number, email, date_of_birth, category, notes, contact_id))
                if cursor.rowcount == 0:
                    cursor.execute("SELECT id FROM contacts WHERE id = %s;", (contact_id,))
                    if not cursor.fetchone():
                        return jsonify({"status": "error", "message": "Contact not found"}), 404
        res_data = {"status": "success", "message": "Contact updated successfully!"}
        dob_details = get_dob_details(date_of_birth)
        if dob_details:
            res_data["dob_details"] = dob_details
            res_data["dob_fact"] = f"🎉 Fun Date Fact: {dob_details['primary_fact']}"
        return jsonify(res_data)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_v1.route("/contacts/<int:contact_id>", methods=["DELETE"])
def delete_contact(contact_id):
    """Deletes a contact from the database."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM contacts WHERE id = %s;", (contact_id,))
                if cursor.rowcount == 0:
                    return jsonify({"status": "error", "message": "Contact not found"}), 404
        return jsonify({"status": "success", "message": "Contact deleted successfully."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# Register canonical /api/v1 blueprint and backwards-compatible /api alias
app.register_blueprint(api_v1, url_prefix="/api/v1")
app.register_blueprint(api_v1, url_prefix="/api", name="api_legacy")


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    print(f"\n=======================================================")
    print(f"  Phone Book App is running on http://127.0.0.1:{port}")
    print(f"=======================================================\n")
    app.run(host="0.0.0.0", port=port, debug=debug)
