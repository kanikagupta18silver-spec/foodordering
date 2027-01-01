import os
import sys
import uuid
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from math import ceil
from pathlib import Path

import django
import qrcode
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR / "backend"


@st.cache_resource
def init_django():
    """Initialize Django ORM, run migrations, and seed sample data once."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()

    from django.core.management import call_command
    from restaurants.models import Restaurant

    call_command("migrate", interactive=False, verbosity=0)
    if Restaurant.objects.count() == 0:
        call_command("seed_sample_restaurants", verbosity=0)
    return True


init_django()

from django.contrib.auth import authenticate, get_user_model  # noqa: E402
from django.db import transaction  # noqa: E402
from django.db.models import Avg, Sum  # noqa: E402
from django.utils import timezone  # noqa: E402
from orders.models import Order, OrderItem  # noqa: E402
from orders.views import CUSTOMIZATION_OPTIONS  # noqa: E402
from recommendations.models import FoodProductionLog  # noqa: E402
from recommendations.views import ALLERGEN_NOTICE, review_sentiment  # noqa: E402
from restaurants.models import Category, FoodItem, Restaurant, RestaurantReview  # noqa: E402

User = get_user_model()

st.set_page_config(
    page_title="SmartDine",
    page_icon=":material/restaurant:",
    layout="wide",
)

# Initialize session state in one clear place.
if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "cart" not in st.session_state:
    st.session_state.cart = []  # List of dicts: food_id, name, restaurant_id, price, qty, customizations
if "selected_restaurant_id" not in st.session_state:
    st.session_state.selected_restaurant_id = None


def get_current_user():
    if not st.session_state.user_id:
        return None
    return User.objects.filter(pk=st.session_state.user_id, is_active=True).first()


def get_demo_customer():
    user, created = User.objects.get_or_create(
        username="demo-guest",
        defaults={
            "email": "demo-guest@example.invalid",
            "first_name": "Demo",
            "last_name": "Guest",
            "user_type": User.UserType.CUSTOMER,
            "delivery_address": "12 Connaught Place, New Delhi",
        },
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user


# Sidebar: account & cart summary
with st.sidebar:
    st.title("SmartDine", anchor=False)
    st.caption("Global cuisine, local love")

    current_user = get_current_user()
    if current_user:
        display_name = (
            f"{current_user.first_name} {current_user.last_name}".strip()
            or current_user.username
        )
        st.success(f"Signed in as {display_name} ({current_user.user_type})")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.user_id = None
            st.rerun()
    else:
        auth_mode = st.segmented_control(
            "Account access",
            ["Sign in", "Sign up"],
            default="Sign in",
            label_visibility="collapsed",
        )
        if auth_mode == "Sign in":
            with st.form("login_form"):
                login_email = st.text_input("Email")
                login_password = st.text_input("Password", type="password")
                if st.form_submit_button("Sign in", width="stretch"):
                    user_obj = User.objects.filter(email=login_email.strip()).first()
                    user = (
                        authenticate(username=user_obj.username, password=login_password)
                        if user_obj
                        else None
                    )
                    if user:
                        st.session_state.user_id = user.id
                        st.rerun()
                    else:
                        st.error("Invalid email or password.")
        else:
            with st.form("signup_form"):
                su_username = st.text_input("Username")
                su_email = st.text_input("Email")
                su_name = st.text_input("First name")
                su_role = st.selectbox(
                    "Account type",
                    [User.UserType.CUSTOMER, User.UserType.RESTAURANT_OWNER],
                )
                su_pass = st.text_input("Password (min 8 chars + special char)", type="password")
                if st.form_submit_button("Create account", width="stretch"):
                    if len(su_pass) < 8 or su_pass.isalnum():
                        st.error("Use at least 8 characters and 1 special character.")
                    elif not su_username.strip() or not su_email.strip():
                        st.error("Username and email are required.")
                    elif User.objects.filter(email=su_email.strip()).exists():
                        st.error("Email is already registered.")
                    else:
                        new_user = User.objects.create_user(
                            username=su_username.strip(),
                            email=su_email.strip(),
                            first_name=su_name.strip(),
                            user_type=su_role,
                            password=su_pass,
                        )
                        st.session_state.user_id = new_user.id
                        st.rerun()

    st.divider()
    cart_count = sum(item["qty"] for item in st.session_state.cart)
    cart_subtotal = sum(Decimal(str(item["price"])) * item["qty"] for item in st.session_state.cart)
    st.metric("Cart items", cart_count)
    st.caption(f"Subtotal: ₹{cart_subtotal:.2f}")
    if cart_count > 0 and st.button("Clear cart", icon=":material/delete:", width="stretch"):
        st.session_state.cart = []
        st.rerun()


# Main header & view switcher
st.title("SmartDine — Multi-restaurant ordering & smart dining", anchor=False)
view = st.segmented_control(
    "Navigation",
    [
        "Explore & order",
        "Smart recommendations",
        "Cart & checkout",
        "My orders & tracking",
        "Owner & admin studio",
    ],
    default="Explore & order",
    label_visibility="collapsed",
)

if view == "Explore & order":
    search_query = st.text_input(
        "Search restaurants or cities",
        placeholder="Search by restaurant name or city (e.g. Jaipur, Mumbai, Bengaluru)...",
        label_visibility="collapsed",
    ).strip().lower()

    restaurants = list(Restaurant.objects.filter(is_active=True).order_by("id"))
    if search_query:
        restaurants = [
            r
            for r in restaurants
            if search_query in r.name.lower() or search_query in r.city.lower()
        ]

    if not restaurants:
        st.info("No restaurants match your search.")
    else:
        rest_options = {r.id: f"{r.name} ({r.city})" for r in restaurants}
        default_id = (
            st.session_state.selected_restaurant_id
            if st.session_state.selected_restaurant_id in rest_options
            else restaurants[0].id
        )
        selected_id = st.selectbox(
            "Choose a restaurant",
            options=list(rest_options.keys()),
            index=list(rest_options.keys()).index(default_id),
            format_func=lambda rid: rest_options[rid],
        )
        st.session_state.selected_restaurant_id = selected_id
        restaurant = next(r for r in restaurants if r.id == selected_id)

        with st.container(border=True):
            st.subheader(restaurant.name, anchor=False)
            st.caption(
                f"{restaurant.city} · {restaurant.address} · "
                f"{'Open now' if restaurant.is_open else 'Closed'}"
            )
            if restaurant.description:
                st.write(restaurant.description)

        categories = list(
            Category.objects.filter(restaurant=restaurant, is_active=True).order_by("name")
        )
        cat_choices = ["All"] + [c.name for c in categories]
        chosen_cat = st.pills("Category", cat_choices, default="All")

        foods_qs = FoodItem.objects.filter(
            restaurant=restaurant,
            is_available=True,
            category__is_active=True,
        ).select_related("category")
        if chosen_cat and chosen_cat != "All":
            foods_qs = foods_qs.filter(category__name=chosen_cat)

        foods = list(foods_qs.order_by("name"))
        if not foods:
            st.info("No menu items available in this category.")
        else:
            cols = st.columns(2)
            for idx, food in enumerate(foods):
                with cols[idx % 2]:
                    with st.container(border=True):
                        diet_label = "Vegetarian" if food.is_vegetarian else "Non-vegetarian"
                        st.markdown(f"**{food.name}** — ₹{food.price:.2f}")
                        st.caption(
                            f"{food.category.name} · {diet_label} · {food.preparation_time} min"
                        )
                        if food.description:
                            st.write(food.description)
                        meta = []
                        if food.calories is not None:
                            meta.append(f"{food.calories} kcal")
                        if food.protein_g is not None:
                            meta.append(f"{food.protein_g}g protein")
                        if food.allergens:
                            meta.append("Allergens: " + ", ".join(food.allergens))
                        if meta:
                            st.caption(" · ".join(meta))

                        selected_custom = st.multiselect(
                            "Customizations",
                            sorted(CUSTOMIZATION_OPTIONS),
                            key=f"cust_{food.id}",
                        )
                        if st.button(
                            "Add to cart",
                            icon=":material/add_shopping_cart:",
                            key=f"add_{food.id}",
                            type="primary",
                            width="stretch",
                        ):
                            existing_rids = {item["restaurant_id"] for item in st.session_state.cart}
                            if existing_rids and restaurant.id not in existing_rids:
                                st.warning(
                                    "Your cart has items from another restaurant. Clear cart first to switch restaurants.",
                                    title="Single-restaurant cart",
                                )
                            else:
                                norm_custom = sorted(selected_custom)
                                matched = next(
                                    (
                                        item
                                        for item in st.session_state.cart
                                        if item["food_id"] == food.id
                                        and item["customizations"] == norm_custom
                                    ),
                                    None,
                                )
                                if matched:
                                    matched["qty"] += 1
                                else:
                                    st.session_state.cart.append(
                                        {
                                            "food_id": food.id,
                                            "name": food.name,
                                            "restaurant_id": restaurant.id,
                                            "restaurant_name": restaurant.name,
                                            "price": float(food.price),
                                            "prep_time": food.preparation_time,
                                            "qty": 1,
                                            "customizations": norm_custom,
                                        }
                                    )
                                st.toast(f"Added {food.name} to cart")
                                st.rerun()

        st.divider()
        st.subheader("Customer reviews", anchor=False)
        reviews = restaurant.reviews.select_related("customer").all()
        if reviews.exists():
            avg = reviews.aggregate(val=Avg("rating"))["val"] or 0
            st.caption(f"Average rating: {avg:.1f} / 5 ({reviews.count()} reviews)")
            for rev in reviews[:10]:
                with st.container(border=True):
                    st.markdown(
                        f"**{rev.customer.first_name or rev.customer.username}** · "
                        f"{'★' * rev.rating} · `{rev.sentiment}`"
                    )
                    if rev.comment:
                        st.write(rev.comment)
        else:
            st.caption("No reviews yet for this restaurant.")

elif view == "Smart recommendations":
    st.subheader("Dietary, allergy & tourist-city dish finder", anchor=False)
    st.info(ALLERGEN_NOTICE, title="Transparent rule-based filtering")

    c1, c2, c3 = st.columns(3)
    with c1:
        diets = st.multiselect(
            "Dietary preferences",
            ["vegetarian", "vegan", "gluten_free", "low_calorie", "high_protein"],
        )
    with c2:
        allergies_raw = st.text_input("Allergies to avoid (comma-separated)", placeholder="peanuts, milk")
    with c3:
        cities = sorted({r.city for r in Restaurant.objects.filter(is_active=True)})
        tourist_city = st.selectbox("Tourist city mode (optional)", ["All cities"] + cities)

    allergies = {a.strip().lower() for a in allergies_raw.split(",") if a.strip()}
    foods = FoodItem.objects.filter(
        is_available=True,
        restaurant__is_active=True,
        restaurant__is_open=True,
        category__is_active=True,
    ).select_related("restaurant", "category")
    if tourist_city != "All cities":
        foods = foods.filter(restaurant__city__iexact=tourist_city)

    matched = []
    for food in foods:
        food_allergens = {str(a).strip().lower() for a in food.allergens}
        ing = food.ingredients.lower()
        if (allergies & food_allergens) or any(a in ing for a in allergies):
            continue
        tags = {str(t).strip().lower() for t in food.dietary_tags}
        if "vegetarian" in diets and not food.is_vegetarian:
            continue
        if "vegan" in diets and "vegan" not in tags:
            continue
        if "gluten_free" in diets and "gluten_free" not in tags:
            continue
        if "low_calorie" in diets and (food.calories is None or food.calories > 450):
            continue
        if "high_protein" in diets and (food.protein_g is None or food.protein_g < 15):
            continue
        score = len(tags & set(diets)) * 10
        if "vegetarian" in diets and food.is_vegetarian:
            score += 10
        if tourist_city != "All cities" and food.is_local_specialty:
            score += 15
        matched.append((score, food))

    matched.sort(key=lambda item: (-item[0], item[1].name.lower()))
    if not matched:
        st.warning("No matching dishes found with current filters.")
    else:
        rows = [
            {
                "Dish": f.name,
                "Restaurant": f.restaurant.name,
                "City": f.restaurant.city,
                "Price (₹)": float(f.price),
                "Calories": f.calories,
                "Protein (g)": float(f.protein_g) if f.protein_g is not None else None,
                "Local specialty": f.is_local_specialty,
                "Score": score,
            }
            for score, f in matched
        ]
        st.dataframe(rows, alt="Recommended dishes matching selected diet and allergies")

elif view == "Cart & checkout":
    st.subheader("Your cart & checkout", anchor=False)
    if not st.session_state.cart:
        st.info("Your cart is empty. Head to Explore & order to add dishes.")
    else:
        for idx, item in enumerate(st.session_state.cart):
            with st.container(border=True):
                c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="center")
                with c1:
                    st.markdown(f"**{item['name']}** ({item['restaurant_name']})")
                    if item["customizations"]:
                        st.caption("Customizations: " + ", ".join(item["customizations"]))
                with c2:
                    st.write(f"Qty: {item['qty']} · ₹{item['price'] * item['qty']:.2f}")
                with c3:
                    if st.button("Remove", key=f"rm_{idx}", width="stretch"):
                        st.session_state.cart.pop(idx)
                        st.rerun()

        subtotal = sum(Decimal(str(i["price"])) * i["qty"] for i in st.session_state.cart)
        delivery_fee = Decimal("40.00")
        total = subtotal + delivery_fee

        with st.container(border=True):
            with st.container(horizontal=True):
                st.metric("Subtotal", f"₹{subtotal:.2f}")
                st.metric("Delivery fee", f"₹{delivery_fee:.2f}")
                st.metric("Total", f"₹{total:.2f}")

            with st.form("checkout_form"):
                active_user = get_current_user()
                address = st.text_area(
                    "Delivery address",
                    value=active_user.delivery_address if active_user else "12 Connaught Place, New Delhi",
                )
                st.caption("Payment method: Cash on Delivery")
                submitted = st.form_submit_button("Place order", type="primary", width="stretch")

                if submitted:
                    if not address.strip():
                        st.error("Please provide a delivery address.")
                    else:
                        customer = active_user or get_demo_customer()
                        rest_id = st.session_state.cart[0]["restaurant_id"]
                        with transaction.atomic():
                            server_sub = Decimal("0.00")
                            est_time = 0
                            food_map = {
                                f.id: f
                                for f in FoodItem.objects.filter(
                                    id__in=[i["food_id"] for i in st.session_state.cart],
                                    is_available=True,
                                    restaurant_id=rest_id,
                                )
                            }
                            if len(food_map) != len({i["food_id"] for i in st.session_state.cart}):
                                st.error("Some items in your cart are unavailable.")
                                st.stop()
                            for item in st.session_state.cart:
                                food = food_map[item["food_id"]]
                                server_sub += food.price * item["qty"]
                                est_time = max(est_time, food.preparation_time)

                            order = Order.objects.create(
                                customer=customer,
                                restaurant_id=rest_id,
                                order_number=f"ORD-{uuid.uuid4().hex[:12].upper()}",
                                delivery_address=address.strip(),
                                subtotal=server_sub,
                                delivery_charge=delivery_fee,
                                total_amount=server_sub + delivery_fee,
                                estimated_preparation_time=est_time,
                            )
                            for item in st.session_state.cart:
                                food = food_map[item["food_id"]]
                                OrderItem.objects.create(
                                    order=order,
                                    food_item=food,
                                    quantity=item["qty"],
                                    price=food.price,
                                    subtotal=food.price * item["qty"],
                                    customizations=item["customizations"],
                                )
                        st.session_state.cart = []
                        st.success(
                            f"Order {order.order_number} placed! Total: ₹{order.total_amount:.2f}",
                            title="Order confirmed",
                        )

elif view == "My orders & tracking":
    st.subheader("Order history & live status", anchor=False)
    customer = get_current_user() or get_demo_customer()
    orders = (
        Order.objects.filter(customer=customer)
        .select_related("restaurant")
        .prefetch_related("items__food_item")
        .order_by("-created_at")
    )
    if not orders.exists():
        st.info("No orders placed yet under this account.")
    else:
        for order in orders[:20]:
            with st.container(border=True):
                st.markdown(
                    f"**{order.order_number}** — {order.restaurant.name} · "
                    f"Status: `{order.status}` · ₹{order.total_amount:.2f}"
                )
                st.caption(
                    f"Address: {order.delivery_address} · Est. prep: {order.estimated_preparation_time} min"
                )
                for oi in order.items.all():
                    cust = f" ({', '.join(oi.customizations)})" if oi.customizations else ""
                    st.write(f"- {oi.food_item.name} × {oi.quantity}{cust} — ₹{oi.subtotal:.2f}")

                if order.status in (Order.OrderStatus.PENDING, Order.OrderStatus.CONFIRMED):
                    if st.button("Cancel order", key=f"cancel_{order.id}"):
                        order.status = Order.OrderStatus.CANCELLED
                        order.save(update_fields=["status", "updated_at"])
                        st.rerun()

                if order.status == Order.OrderStatus.DELIVERED and not hasattr(order, "review"):
                    with st.form(f"rev_{order.id}"):
                        rating = st.slider("Rating", 1, 5, 5)
                        comment = st.text_input("Review comment")
                        if st.form_submit_button("Submit review"):
                            sentiment = review_sentiment(comment, rating)
                            RestaurantReview.objects.create(
                                customer=customer,
                                restaurant=order.restaurant,
                                order=order,
                                rating=rating,
                                comment=comment.strip(),
                                sentiment=sentiment,
                            )
                            st.success(f"Review saved ({sentiment}).")
                            st.rerun()

elif view == "Owner & admin studio":
    st.subheader("Platform analytics, QR menus & forecasting", anchor=False)
    revenue = (
        Order.objects.exclude(status=Order.OrderStatus.CANCELLED).aggregate(total=Sum("total_amount"))[
            "total"
        ]
        or Decimal("0.00")
    )
    with st.container(horizontal=True):
        st.metric("Restaurants", Restaurant.objects.filter(is_active=True).count())
        st.metric("Menu items", FoodItem.objects.filter(is_available=True).count())
        st.metric("Total orders", Order.objects.count())
        st.metric("Revenue", f"₹{revenue:.2f}")

    all_restaurants = list(Restaurant.objects.filter(is_active=True).order_by("id"))
    if all_restaurants:
        st.divider()
        c_qr, c_status = st.columns(2)
        with c_qr:
            st.markdown("#### Menu QR code generator")
            qr_rest = st.selectbox(
                "Restaurant for QR code",
                all_restaurants,
                format_func=lambda r: f"{r.name} ({r.city})",
            )
            menu_url = f"https://kanikagupta18silver-spec.github.io/foodordering/frontend/restaurant-menu.html?id={qr_rest.id}"
            qr = qrcode.QRCode(box_size=6, border=3)
            qr.add_data(menu_url)
            qr.make(fit=True)
            buf = BytesIO()
            qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
            st.image(
                buf.getvalue(),
                caption=menu_url,
                alt=f"QR code linking to menu for {qr_rest.name}",
                width=220,
            )

        with c_status:
            st.markdown("#### Update order status")
            recent_orders = list(Order.objects.select_related("restaurant").order_by("-created_at")[:15])
            if recent_orders:
                target_order = st.selectbox(
                    "Order",
                    recent_orders,
                    format_func=lambda o: f"{o.order_number} ({o.restaurant.name} — {o.status})",
                )
                new_status = st.selectbox(
                    "New status",
                    [choice[0] for choice in Order.OrderStatus.choices],
                    index=[choice[0] for choice in Order.OrderStatus.choices].index(target_order.status),
                )
                if st.button("Update status", type="primary"):
                    target_order.status = new_status
                    target_order.save(update_fields=["status", "updated_at"])
                    st.success(f"Updated {target_order.order_number} to {new_status}.")
            else:
                st.info("Place an order first to manage order statuses.")

    st.divider()
    st.markdown("#### Demand & food waste forecast")
    today = timezone.localdate()
    recent_start = today - timedelta(days=14)
    recent_items = OrderItem.objects.filter(
        order__created_at__date__gte=recent_start
    ).exclude(order__status=Order.OrderStatus.CANCELLED).select_related("food_item", "order__restaurant")

    sold_counts = {}
    for item in recent_items:
        sold_counts[item.food_item_id] = sold_counts.get(item.food_item_id, 0) + item.quantity

    demand_rows = [
        {
            "Dish": f.name,
            "Restaurant": f.restaurant.name,
            "Sold (14d)": sold_counts.get(f.id, 0),
            "Est. next 7d": round((sold_counts.get(f.id, 0) / 14) * 7, 1),
        }
        for f in FoodItem.objects.filter(is_available=True).select_related("restaurant")
    ]
    st.dataframe(demand_rows, alt="Statistical 7-day demand forecast based on trailing 14 days of orders")

    prod_exp = st.expander("Log daily production & view waste forecast", on_change="rerun")
    if prod_exp.open:
        with prod_exp:
            foods_all = list(FoodItem.objects.filter(is_available=True).select_related("restaurant"))
            if foods_all:
                with st.form("prod_log_form"):
                    chosen_food = st.selectbox(
                        "Dish",
                        foods_all,
                        format_func=lambda f: f"{f.name} ({f.restaurant.name})",
                    )
                    log_date = st.date_input("Date", value=today, max_value=today)
                    c1, c2, c3 = st.columns(3)
                    prep_qty = c1.number_input("Prepared", min_value=0, value=20)
                    sold_qty = c2.number_input("Sold", min_value=0, value=16)
                    waste_qty = c3.number_input("Wasted", min_value=0, value=4)
                    if st.form_submit_button("Save production log"):
                        if sold_qty + waste_qty > prep_qty:
                            st.error("Sold + wasted cannot exceed prepared quantity.")
                        else:
                            FoodProductionLog.objects.update_or_create(
                                food_item=chosen_food,
                                date=log_date,
                                defaults={
                                    "restaurant": chosen_food.restaurant,
                                    "prepared_quantity": prep_qty,
                                    "sold_quantity": sold_qty,
                                    "wasted_quantity": waste_qty,
                                },
                            )
                            st.success("Production log saved.")

            logs = FoodProductionLog.objects.select_related("food_item", "restaurant").all()
            if logs.exists():
                grouped = {}
                for log in logs:
                    entry = grouped.setdefault(
                        log.food_item_id,
                        {
                            "Dish": log.food_item.name,
                            "Restaurant": log.restaurant.name,
                            "prepared": 0,
                            "sold": 0,
                            "wasted": 0,
                            "days": 0,
                        },
                    )
                    entry["prepared"] += log.prepared_quantity
                    entry["sold"] += log.sold_quantity
                    entry["wasted"] += log.wasted_quantity
                    entry["days"] += 1
                waste_rows = [
                    {
                        "Dish": e["Dish"],
                        "Restaurant": e["Restaurant"],
                        "Days logged": e["days"],
                        "Waste %": round((e["wasted"] / e["prepared"] * 100) if e["prepared"] else 0, 1),
                        "Suggested next-day prep": ceil(e["sold"] / e["days"]),
                    }
                    for e in grouped.values()
                ]
                st.dataframe(waste_rows, alt="Food waste forecast from production logs")
