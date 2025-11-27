# hotel_management.py
# Full program: Booking, Room Service, Food Ordering, Checkout, Cancellations, Exit
# Uses: rooms.csv (room_no,type,available) and user_data.csv
# Aadhaar live input (groups of 4, max 14 chars with hyphens) via msvcrt (Windows).
# GST 3% is applied to service/food totals when confirming and added to user's expenditure.
# Booking now generates a 4-digit token saved with the booking; subsequent actions use token.

import csv
import os
import re
import random
from datetime import datetime, timedelta
from math import ceil

ROOMS_CSV = "rooms.csv"
USER_DATA_CSV = "user_data.csv"

# Rate per day (no nights distinction)
RATES = {
    "economy": 500,
    "deluxe": 1200,
    "luxury": 3000
}

GST_PERCENT = 3  # 3% GST on services / food when added
FIXED_CANCELLATION_FEE = 200  # Fixed ₹200 cancellation fee

# Try importing msvcrt for live input; provide a fallback if unavailable (cross-platform).
try:
    import msvcrt
except Exception:
    msvcrt = None


# --- Utilities for files & data ---
def ensure_files_exist():
    """Ensure required CSV files exist with initial data"""
    if not os.path.isfile(ROOMS_CSV):
        with open(ROOMS_CSV, "w", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["room_no", "type", "available"])
            writer.writerows([
                ["105", "Economy", "True"],
                ["201", "Deluxe", "True"],
                ["202", "Deluxe", "True"],
                ["203", "Deluxe", "True"],
                ["204", "Deluxe", "True"],
                ["205", "Deluxe", "True"],
                ["301", "Luxury", "True"],
                ["302", "Luxury", "True"],
                ["303", "Luxury", "True"],
                ["304", "Luxury", "True"],
                ["305", "Luxury", "True"],
            ])
    if not os.path.isfile(USER_DATA_CSV):
        open(USER_DATA_CSV, "a", encoding="utf-8").close()


def read_rooms():
    """Read room data from CSV file"""
    rooms = []
    with open(ROOMS_CSV, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rooms.append({
                "room": row["room_no"].strip(),
                "type": row["type"].strip().lower(),
                "available": row["available"].strip().lower() == "true"
            })
    return rooms


def write_rooms(rooms):
    """Write room data to CSV file"""
    with open(ROOMS_CSV, "w", newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["room_no", "type", "available"])
        for r in rooms:
            writer.writerow([r["room"], r["type"].capitalize(), "True" if r["available"] else "False"])


def read_user_data():
    """
    Data format per record (8 fields, separated by %):
      [0] name (First_Last)
      [1] aadhaar (formatted)
      [2] token (4-digit string)
      [3] room_type
      [4] room_no
      [5] room_charge (room cost only)
      [6] additional_charges (services + food)
      [7] checkout_date (dd-mm-YYYY)
    """
    data = []
    if not os.path.isfile(USER_DATA_CSV):
        return data
    with open(USER_DATA_CSV, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("%")
            while len(parts) < 8:
                parts.append("0")  # Default additional_charges to 0
            data.append(parts[:8])
    return data


def write_user_data(data):
    """Write user data to CSV file"""
    with open(USER_DATA_CSV, "w", encoding="utf-8") as f:
        for d in data:
            f.write("%".join(d) + "\n")


# Normalize Aadhaar (remove hyphens)
def aadhaar_norm(a):
    return a.replace("-", "").upper()


# --- Aadhaar live formatted input ---
def format_live(s):
    s = re.sub(r'[^A-Z0-9]', '', s.upper())[:12]
    groups = [s[i:i+4] for i in range(0, len(s), 4) if s[i:i+4]]
    return "-".join(groups)


def live_aadhaar_input(prompt="Enter Aadhaar: "):
    """Real-time Aadhaar input with automatic formatting.
    If msvcrt is not available (non-Windows), fall back to normal input with formatting.
    """
    if msvcrt is None:
        # Fallback: read normal input and format
        raw = input(prompt).strip()
        raw = re.sub(r'[^A-Za-z0-9]', '', raw).upper()[:12]
        formatted = format_live(raw)
        if len(formatted) != 14:
            print(f"\n❌ Invalid Aadhaar! Must be exactly 14 characters (including hyphens). Got {len(formatted)} characters.")
            return None
        return formatted

    print(prompt, end="", flush=True)
    raw = ""
    formatted = format_live(raw)  # initialize
    while True:
        ch = msvcrt.getch()
        # Handle Enter
        if ch in (b'\r', b'\n'):
            print()
            break
        # Ctrl-C
        if ch == b'\x03':
            raise KeyboardInterrupt
        # Handle special keys (arrows, function keys)
        if ch in (b'\x00', b'\xe0'):
            # consume the next byte and ignore special key
            try:
                msvcrt.getch()
            except Exception:
                pass
            continue
        # Backspace
        if ch == b'\x08':
            raw = raw[:-1]
        else:
            try:
                c = ch.decode(errors="ignore").upper()
            except Exception:
                c = ""
            if c.isalnum() and len(raw) < 12:
                raw += c
        formatted = format_live(raw)
        # Clear the line and reprint
        print("\r" + prompt + formatted + "   ", end="", flush=True)

    # Validate Aadhaar length (14 characters with hyphens)
    if len(formatted) != 14:
        print(f"\n❌ Invalid Aadhaar! Must be exactly 14 characters (including hyphens). Got {len(formatted)} characters.")
        return None
    return formatted


# --- Helpers ---
def find_user_by_token(token):
    """Find user by token in user data"""
    data = read_user_data()
    for rec in data:
        if rec[2] == token:
            return rec, data
    return None, data


def find_user_by_aadhaar(aadhaar):
    """Find user by Aadhaar number"""
    data = read_user_data()
    norm = aadhaar_norm(aadhaar)
    for rec in data:
        if aadhaar_norm(rec[1]) == norm:
            return rec, data
    return None, data


def input_int(msg):
    """Get integer input with validation"""
    while True:
        x = input(msg).strip()
        if x.isdigit():
            return int(x)
        print("Enter a valid number.")


def print_hotel_header_box():
    """Print hotel header with ASCII art"""
    logo = ""
    print("=" * 60)
    for line in logo:
        print(line.center(60))
    print("ASCII HOTEL UK".center(60))
    print("=" * 60)


def print_sql_box_header(title, cols):
    """Print SQL-style box header"""
    total_w = sum(w for _, w in cols) + len(cols) * 3 + 1
    print("+" + "-" * (total_w - 2) + "+")
    centered = f" {title} ".center(total_w - 2)
    print("|" + centered + "|")
    # Use '+' between segments for correct table borders
    print("+" + "+".join("-" * (w + 2) for _, w in cols) + "+")
    header_line = "|"
    for h, w in cols:
        header_line += " " + h.ljust(w) + " |"
    print(header_line)
    print("+" + "+".join("-" * (w + 2) for _, w in cols) + "+")


def print_sql_box_footer(cols):
    """Print SQL-style box footer"""
    total_w = sum(w for _, w in cols) + len(cols) * 3 + 1
    print("+" + "-" * (total_w - 2) + "+")


def print_sql_box_rows(rows, cols):
    """Print rows in SQL-style box"""
    for row in rows:
        line = "|"
        for i, (_, w) in enumerate(cols):
            # Safely fetch value from row (if missing, use empty string)
            val = ""
            try:
                val = row[i]
            except Exception:
                val = ""
            line += " " + str(val).ljust(w) + " |"
        print(line)


# --- Booking ---
def booking():
    """Handle room booking process"""
    print("\n===== ROOM BOOKING =====\n")
    firstname = input("First name: ").strip().capitalize()
    lastname = input("Last name: ").strip().capitalize()

    aadhaar = live_aadhaar_input("Enter Aadhaar: ")
    if aadhaar is None:
        return

    existing, _ = find_user_by_aadhaar(aadhaar)
    if existing:
        print("\n❌ Booking Denied.")
        print(f"A guest with Aadhaar {aadhaar} is already checked-in.")
        print("Please checkout the previous record first.\n")
        return

    rooms = read_rooms()
    type_count = {"economy": 0, "deluxe": 0, "luxury": 0}
    for r in rooms:
        if r["available"]:
            type_count[r["type"]] += 1

    print_sql_box_header("ROOM AVAILABILITY", [("Room Type", 15), ("Available", 10)])
    rows = [
        ["Economy", type_count['economy']],
        ["Deluxe", type_count['deluxe']],
        ["Luxury", type_count['luxury']]
    ]
    print_sql_box_rows(rows, [("Room Type", 15), ("Available", 10)])
    print_sql_box_footer([("Room Type", 15), ("Available", 10)])
    print()

    room_types = {"1": "economy", "2": "deluxe", "3": "luxury"}
    while True:
        print_sql_box_header("ROOM TYPES", [("Option", 8), ("Type", 10), ("Rate/Day", 10)])
        rows = [
            ["1", "Economy", "₹500"],
            ["2", "Deluxe", "₹1200"],
            ["3", "Luxury", "₹3000"]
        ]
        print_sql_box_rows(rows, [("Option", 8), ("Type", 10), ("Rate/Day", 10)])
        print_sql_box_footer([("Option", 8), ("Type", 10), ("Rate/Day", 10)])
        ch = input("Select room type: ").strip()
        if ch in room_types:
            room_type = room_types[ch]
            break
        print("Invalid choice.")

    days = input_int("Total days to stay: ")

    room_no = None
    for r in rooms:
        if r["type"] == room_type and r["available"]:
            r["available"] = False
            room_no = r["room"]
            break

    if room_no is None:
        print("\n⚠ No room available for this category.\n")
        return

    room_charge = RATES[room_type] * days

    print(f"\nEstimated Room Charge: ₹{room_charge}")
    confirm = input("Confirm booking? (y/n): ").strip().lower()

    if confirm != "y":
        for r in rooms:
            if r["room"] == room_no:
                r["available"] = True
                break
        write_rooms(rooms)
        print("\n❌ Booking Cancelled. Returning to menu.\n")
        return

    write_rooms(rooms)
    checkin = datetime.now()
    checkout = (checkin + timedelta(days=days)).strftime("%d-%m-%Y")

    # generate unique 4-digit token
    data = read_user_data()
    existing_tokens = {rec[2] for rec in data if len(rec) > 2 and rec[2]}
    token = None
    for _ in range(10):  # try up to 10 times to avoid rare collision
        t = str(random.randint(1000, 9999))
        if t not in existing_tokens:
            token = t
            break
    if token is None:
        # fallback (unlikely): pick an unused by linear scan
        for i in range(1000, 10000):
            t = str(i)
            if t not in existing_tokens:
                token = t
                break

    entry_name = f"{firstname}_{lastname}"
    if token is None:
        print("\n❌ Could not generate token. Try again.")
        return

    # save record: name, aadhaar, token, room_type, room_no, room_charge, additional_charges, checkout_date
    data.append([entry_name, aadhaar, token, room_type, room_no, str(int(room_charge)), "0", checkout])
    write_user_data(data)

    print_hotel_header_box()
    print_sql_box_header("BOOKING RECEIPT", [("Field", 18), ("Value", 36)])
    rows = [
        ["Guest Name", firstname + " " + lastname],
        ["Aadhaar", aadhaar],
        ["Token", token],
        ["Room Type", room_type.capitalize()],
        ["Room Number", room_no],
        ["Stay (days)", str(days)],
        ["Check-In", checkin.strftime('%d-%m-%Y')],
        ["Check-Out", checkout],
        ["Room Charge", "₹" + str(room_charge)]
    ]
    print_sql_box_rows(rows, [("Field", 18), ("Value", 36)])
    print_sql_box_footer([("Field", 18), ("Value", 36)])
    print("\n")
    print(f"NOTE: Keep your token safe. Use Token {token} for Room Service, Food, and Checkout.\n")


# --- Room Service ---
SERVICE_MENU = {
    "1": ("Laundry (per cloth)", 15, "Count no. of clothes"),
    "2": ("Room Cleaning", 0, "Free"),
    "3": ("Wi-Fi Speed Upgrade (per day)", 50, "Per day"),
    # bottled water will be handled with size choices below
    "4": ("Bottled Water", 0, "Sizes: 500 ml, 1 l, 2 l, 5 l")
}

# Water sizes and prices (you can adjust prices here)
WATER_SIZES = {
    "1": ("500 ml", 20),
    "2": ("1 l", 35),
    "3": ("2 l", 60),
    "4": ("5 l", 140)
}


def room_service():
    """Handle room service requests and billing"""
    print("\n===== ROOM SERVICE =====\n")
    token = input("Enter Guest Token (4 digits): ").strip()
    if not token.isdigit() or len(token) != 4:
        print("\n❌ Invalid token format. Must be 4 digits.\n")
        return

    user_rec, all_data = find_user_by_token(token)
    if not user_rec:
        print("\n⚠ No booking found for that token.\n")
        return

    guest_name = user_rec[0].replace('_', ' ')
    aadhaar = user_rec[1]
    room_type = user_rec[3].capitalize()
    room_no = user_rec[4]
    room_charge = int(user_rec[5])
    additional_charges = int(user_rec[6])
    total_bill = room_charge + additional_charges

    print_sql_box_header("GUEST DETAILS", [("Field", 15), ("Value", 20)])
    rows = [
        ["Name", guest_name],
        ["Aadhaar", aadhaar],
        ["Token", token],
        ["Room Type", room_type],
        ["Room Number", room_no],
        ["Room Charge", "₹" + str(room_charge)],
        ["Additional", "₹" + str(additional_charges)],
        ["Total Bill", "₹" + str(total_bill)]
    ]
    print_sql_box_rows(rows, [("Field", 15), ("Value", 20)])
    print_sql_box_footer([("Field", 15), ("Value", 20)])
    print()

    service_total = 0
    service_cart = []

    while True:
        print_sql_box_header("AVAILABLE SERVICES", [("Option", 8), ("Service", 35), ("Price", 10), ("Details", 20)])
        rows = []
        for k, v in SERVICE_MENU.items():
            price_display = f"₹{v[1]}" if v[1] else "-"
            rows.append([k, v[0], price_display, v[2]])
        print_sql_box_rows(rows, [("Option", 8), ("Service", 35), ("Price", 10), ("Details", 20)])
        print_sql_box_footer([("Option", 8), ("Service", 35), ("Price", 10), ("Details", 20)])

        print_sql_box_header("CURRENT SELECTION", [("Service", 35), ("Qty", 8), ("Amount", 10)])
        if service_cart:
            print_sql_box_rows(service_cart, [("Service", 35), ("Qty", 8), ("Amount", 10)])
        else:
            print("| No services selected".ljust(56) + "|")
        print_sql_box_footer([("Service", 35), ("Qty", 8), ("Amount", 10)])
        print(f"Current service subtotal: ₹{service_total}\n")

        print("1) Add Laundry")
        print("2) Add Room Cleaning")
        print("3) Add Wi-Fi Upgrade")
        print("4) Add Bottled Water")
        print("5) Confirm & Add to Bill / Request Service")
        print("6) Cancel and return")
        choice = input("Select option (1-6): ").strip()

        if choice == "1":
            cnt = input_int("Number of clothes: ")
            amount = cnt * SERVICE_MENU["1"][1]
            service_total += amount
            service_cart.append([SERVICE_MENU["1"][0], cnt, f"₹{amount}"])
            print(f"Added Laundry ₹{amount}.")
        elif choice == "2":
            service_cart.append([SERVICE_MENU["2"][0], 1, "₹0"])
            print("Room Cleaning requested (no charge).")
        elif choice == "3":
            days = input_int("Number of days for Wi-Fi upgrade: ")
            amount = days * SERVICE_MENU["3"][1]
            service_total += amount
            service_cart.append([SERVICE_MENU["3"][0], days, f"₹{amount}"])
            print(f"Added Wi-Fi upgrade ₹{amount}.")
        elif choice == "4":
            # Bottled water flow: select size, qty
            print_sql_box_header("WATER SIZES & PRICES", [("Option", 8), ("Size", 12), ("Price", 10)])
            wrows = []
            for k, v in WATER_SIZES.items():
                wrows.append([k, v[0], f"₹{v[1]}"])
            print_sql_box_rows(wrows, [("Option", 8), ("Size", 12), ("Price", 10)])
            print_sql_box_footer([("Option", 8), ("Size", 12), ("Price", 10)])

            size_choice = input("Select water size option: ").strip()
            if size_choice not in WATER_SIZES:
                print("Invalid size choice. Returning to services menu.")
                continue
            qty = input_int("Quantity: ")
            size_label, size_price = WATER_SIZES[size_choice]
            amount = qty * size_price
            service_total += amount
            service_cart.append([f"Bottled Water ({size_label})", qty, f"₹{amount}"])
            print(f"Added {qty} x Bottled Water ({size_label}) = ₹{amount}.")
        elif choice == "5":
            if not service_cart:
                print("No services selected. Nothing to add.")
                return

            if service_total <= 0:
                confirm = input("Confirm request and send staff to room? (y/n): ").strip().lower()
                if confirm == "y":
                    print(f"\n✔ Service request confirmed for {guest_name}. Staff will attend to room {room_no} shortly.")
                else:
                    print("Cancelled adding services.")
                return

            gst = ceil(service_total * GST_PERCENT / 100)
            total_with_gst = service_total + gst

            print_sql_box_header("SERVICE SUMMARY", [("Description", 20), ("Amount", 15)])
            rows = [
                ["Subtotal", f"₹{service_total}"],
                [f"GST @{GST_PERCENT}%", f"₹{gst}"],
                ["Total", f"₹{total_with_gst}"]
            ]
            print_sql_box_rows(rows, [("Description", 20), ("Amount", 15)])
            print_sql_box_footer([("Description", 20), ("Amount", 15)])

            confirm = input("Confirm and add to guest bill? (y/n): ").strip().lower()
            if confirm == "y":
                for rec in all_data:
                    if rec[2] == token:
                        # Update additional charges (field [6])
                        rec[6] = str(int(rec[6]) + int(total_with_gst))
                        break
                write_user_data(all_data)
                print(f"\n✔ Service charges added to {guest_name}'s bill. Order confirmed — staff coming to room {room_no}.")
            else:
                print("Cancelled adding services.")
            return
        elif choice == "6":
            print("Cancelled. Returning to main menu.")
            return
        else:
            print("Invalid option.")


# --- Food Ordering ---
FOOD_MENU = {
    "1": ("Aloo Paratha", 60),
    "2": ("Bread Omelet", 50),
    "3": ("Poha", 40),
    "4": ("Tea", 15),
    "5": ("Veg Thali", 120),
    "6": ("Chicken Thali", 180),
    "7": ("Paneer Curry", 130),
    "8": ("Steamed Rice", 50),
    "9": ("Roti (2 pcs)", 10),
    "10": ("French Fries", 70),
    "11": ("Sandwich", 60),
    "12": ("Maggi", 40),
    "13": ("Water Bottle", 20),
    "14": ("Cold Drink", 35),
    "15": ("Coffee", 25)
}


def food_ordering():
    """Handle food ordering and billing"""
    print("\n===== FOOD ORDERING =====\n")
    token = input("Enter Guest Token (4 digits): ").strip()
    if not token.isdigit() or len(token) != 4:
        print("\n❌ Invalid token format. Must be 4 digits.\n")
        return

    user_rec, all_data = find_user_by_token(token)
    if not user_rec:
        print("\n⚠ No booking found for that token.\n")
        return

    guest_name = user_rec[0].replace('_', ' ')
    aadhaar = user_rec[1]
    room_no = user_rec[4]
    room_charge = int(user_rec[5])
    additional_charges = int(user_rec[6])
    total_bill = room_charge + additional_charges

    print_sql_box_header("GUEST DETAILS", [("Field", 15), ("Value", 20)])
    rows = [
        ["Name", guest_name],
        ["Aadhaar", aadhaar],
        ["Token", token],
        ["Room Number", room_no],
        ["Room Charge", "₹" + str(room_charge)],
        ["Additional", "₹" + str(additional_charges)],
        ["Total Bill", "₹" + str(total_bill)]
    ]
    print_sql_box_rows(rows, [("Field", 15), ("Value", 20)])
    print_sql_box_footer([("Field", 15), ("Value", 20)])
    print()

    cart = {}
    subtotal = 0

    while True:
        print_sql_box_header("FOOD MENU", [("Option", 8), ("Item", 20), ("Price", 10)])
        rows = []
        for k, v in FOOD_MENU.items():
            rows.append([k, v[0], f"₹{v[1]}"])
        print_sql_box_rows(rows, [("Option", 8), ("Item", 20), ("Price", 10)])
        print_sql_box_footer([("Option", 8), ("Item", 20), ("Price", 10)])

        if cart:
            print_sql_box_header("CURRENT ORDER", [("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])
            cart_rows = []
            for item_num, qty in cart.items():
                name, price = FOOD_MENU[item_num]
                cart_rows.append([name, qty, f"₹{price}", f"₹{price * qty}"])
            print_sql_box_rows(cart_rows, [("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])
            print_sql_box_footer([("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])
            print(f"Current subtotal: ₹{subtotal}\n")

        print("\n1) Add Item to Order")
        print("2) Confirm Order & Add to Bill")
        print("3) Cancel Order")
        choice = input("Select option (1-3): ").strip()

        if choice == "1":
            item_choice = input("Enter item number: ").strip()
            if item_choice not in FOOD_MENU:
                print("Invalid item number. Try again.")
                continue

            qty = input_int("Qty: ")
            cart[item_choice] = cart.get(item_choice, 0) + qty
            name, price = FOOD_MENU[item_choice]
            line_total = price * qty
            subtotal += line_total
            print(f"\nAdded to cart: {qty} x {name} = ₹{line_total}")

        elif choice == "2":
            if not cart:
                print("No items selected. Please add items first.")
                continue

            gst = ceil(subtotal * GST_PERCENT / 100)
            total = subtotal + gst

            print_sql_box_header("FINAL ORDER SUMMARY", [("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])
            final_rows = []
            for item_num, qty in cart.items():
                name, price = FOOD_MENU[item_num]
                final_rows.append([name, qty, f"₹{price}", f"₹{price * qty}"])
            print_sql_box_rows(final_rows, [("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])
            print_sql_box_footer([("Item", 20), ("Qty", 8), ("Price", 10), ("Total", 10)])

            print_sql_box_header("BILL SUMMARY", [("Description", 20), ("Amount", 15)])
            bill_rows = [
                ["Subtotal", f"₹{subtotal}"],
                [f"GST @{GST_PERCENT}%", f"₹{gst}"],
                ["Total", f"₹{total}"]
            ]
            print_sql_box_rows(bill_rows, [("Description", 20), ("Amount", 15)])
            print_sql_box_footer([("Description", 20), ("Amount", 15)])

            confirm = input("Confirm order and add to guest bill? (y/n): ").strip().lower()
            if confirm == "y":
                for rec in all_data:
                    if rec[2] == token:
                        rec[6] = str(int(rec[6]) + total)
                        break
                write_user_data(all_data)
                print(f"\n✔ Food charges added to {guest_name}'s bill. Order confirmed — staff coming to room {room_no}.")
            else:
                print("Order cancelled.")
            return

        elif choice == "3":
            print("Order cancelled. Returning to main menu.")
            return
        else:
            print("Invalid option. Please select 1-3.")


# --- Checkout ---
def checkout():
    """Handle guest checkout process"""
    print("\n===== CHECKOUT =====\n")
    token = input("Enter Guest Token (4 digits) to checkout: ").strip()
    if not token.isdigit() or len(token) != 4:
        print("\n❌ Invalid token format. Must be 4 digits.\n")
        return

    data = read_user_data()
    found_idx = None
    for i, rec in enumerate(data):
        if rec[2] == token:
            found_idx = i
            break
    if found_idx is None:
        print("\n⚠ No guest found with this token.\n")
        return

    rec = data[found_idx]
    name = rec[0].replace("_", " ")
    room_charge = int(rec[5])
    additional_charges = int(rec[6])
    total_amount = room_charge + additional_charges
    checkout_date = datetime.now().strftime("%d-%m-%Y")

    print_hotel_header_box()
    print_sql_box_header("CHECKOUT RECEIPT", [("Field", 20), ("Value", 34)])
    rows = [
        ["Guest Name", name],
        ["Aadhaar", rec[1]],
        ["Token", rec[2]],
        ["Room Number", rec[4]],
        ["Room Type", rec[3].capitalize()],
        ["Check-Out", checkout_date],
        ["Room Charge", "₹" + str(room_charge)],
        ["Additional Charges", "₹" + str(additional_charges)],
        ["Total Amount Due", "₹" + str(total_amount)]
    ]
    print_sql_box_rows(rows, [("Field", 20), ("Value", 34)])
    print_sql_box_footer([("Field", 20), ("Value", 34)])
    print("\n")

    confirm = input("Confirm checkout and pay the amount? (y/n): ").strip().lower()
    if confirm != "y":
        print("Checkout cancelled.")
        return

    rooms = read_rooms()
    for r in rooms:
        if r["room"] == rec[4]:
            r["available"] = True
            break
    write_rooms(rooms)

    data.pop(found_idx)
    write_user_data(data)

    print("\n✔ Checkout complete. Payment received.")
    print("Thank you! Have a safe journey.\n")


# --- Cancellations ---
def cancellations():
    """Handle booking cancellations with fee calculation"""
    print("\n===== BOOKING CANCELLATION =====\n")
    token = input("Enter Guest Token (4 digits) to cancel booking: ").strip()
    if not token.isdigit() or len(token) != 4:
        print("\n❌ Invalid token format. Must be 4 digits.\n")
        return

    data = read_user_data()
    found_idx = None
    for i, rec in enumerate(data):
        if rec[2] == token:
            found_idx = i
            break
    if found_idx is None:
        print("\n⚠ No booking found with this token.\n")
        return

    rec = data[found_idx]
    name = rec[0].replace("_", " ")
    room_charge = int(rec[5])
    additional_charges = int(rec[6])

    # Calculate cancellation charges
    cancellation_fee = FIXED_CANCELLATION_FEE
    total_amount_due = cancellation_fee + additional_charges

    print_hotel_header_box()
    print_sql_box_header("CANCELLATION DETAILS", [("Field", 20), ("Value", 34)])
    rows = [
        ["Guest Name", name],
        ["Aadhaar", rec[1]],
        ["Token", rec[2]],
        ["Room Number", rec[4]],
        ["Room Type", rec[3].capitalize()],
        ["Room Charge", "₹" + str(room_charge)],
        ["Additional Charges", "₹" + str(additional_charges)],
        ["Cancellation Fee", "₹" + str(cancellation_fee)],
        ["Total Amount Due", "₹" + str(total_amount_due)]
    ]
    print_sql_box_rows(rows, [("Field", 20), ("Value", 34)])
    print_sql_box_footer([("Field", 20), ("Value", 34)])
    print("\n")

    confirm = input("Confirm cancellation and pay cancellation charges? (y/n): ").strip().lower()
    if confirm != "y":
        print("Cancellation aborted.")
        return

    # Free the room
    rooms = read_rooms()
    for r in rooms:
        if r["room"] == rec[4]:
            r["available"] = True
            break
    write_rooms(rooms)

    # Remove guest record
    data.pop(found_idx)
    write_user_data(data)

    print("\n✔ Booking cancellation complete.")
    print(f"Cancellation charges of ₹{total_amount_due} received.")
    print("We hope to serve you better in the future.\n")


# --- View Bookings ---
def view_all_bookings():
    """Display all current bookings"""
    data = read_user_data()
    if not data:
        print("\nNo active bookings.\n")
        return

    cols = [("Name", 20), ("Aadhaar", 18), ("Token", 6), ("Room", 8), ("Type", 10), ("Room Charge", 12), ("Additional", 12), ("Total", 10), ("Checkout", 12)]
    print_sql_box_header("CURRENT BOOKINGS", cols)
    for rec in data:
        name = rec[0].replace("_", " ")
        aadhaar = rec[1]
        token = rec[2]
        room = rec[4]
        rtype = rec[3].capitalize()
        room_charge = "₹" + rec[5]
        additional = "₹" + rec[6]
        total = "₹" + str(int(rec[5]) + int(rec[6]))
        checkout = rec[7]
        print(f"| {name.ljust(20)} | {aadhaar.ljust(18)} | {token.ljust(6)} | {room.ljust(8)} | {rtype.ljust(10)} | {room_charge.ljust(12)} | {additional.ljust(12)} | {total.ljust(10)} | {checkout.ljust(12)} |")
    print_sql_box_footer(cols)
    print()


# --- Main menu ---
def main_menu():
    """Main program menu"""
    ensure_files_exist()
    while True:
        print("\n===== HOTEL MANAGEMENT MENU =====")
        print("1) Book Room")
        print("2) Room Service")
        print("3) Food Ordering")
        print("4) Checkout Guest")
        print("5) Cancel Booking")
        print("6) View All Bookings")
        print("7) Exit")
        choice = input("Enter choice (1-7): ").strip()
        if choice == "1":
            booking()
        elif choice == "2":
            room_service()
        elif choice == "3":
            food_ordering()
        elif choice == "4":
            checkout()
        elif choice == "5":
            cancellations()
        elif choice == "6":
            view_all_bookings()
        elif choice == "7":
            print("\nExiting... Thank you!\n")
            break
        else:
            print("Invalid choice. Enter 1-7.")


if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\n\nInterrupted. Exiting safely.")
