// Shared client for the local Django REST API.
(function () {
    const API_BASE = "http://127.0.0.1:8000/api";
    const CART_KEY = "smartdineCart";
    const TOKEN_KEY = "smartdineToken";

    const DEMO_RESTAURANTS = [
        { id: 1, name: "Jaipur Heritage Kitchen", city: "Jaipur", is_open: true, is_active: true, description: "Sample Rajasthani home-style dishes." },
        { id: 2, name: "Mumbai Coastal Table", city: "Mumbai", is_open: true, is_active: true, description: "Sample coastal kitchen featuring Maharashtrian and Konkan dishes." },
        { id: 3, name: "Bengaluru Garden Cafe", city: "Bengaluru", is_open: true, is_active: true, description: "Sample South Indian cafe with plant-based and local options." }
    ];
    const DEMO_CATEGORIES = {
        1: [{ id: 101, restaurant: 1, name: "Rajasthani Starters" }, { id: 102, restaurant: 1, name: "Rajasthani Mains" }, { id: 103, restaurant: 1, name: "Sweets and Drinks" }],
        2: [{ id: 201, restaurant: 2, name: "Street Snacks" }, { id: 202, restaurant: 2, name: "Coastal Mains" }, { id: 203, restaurant: 2, name: "Desserts and Drinks" }],
        3: [{ id: 301, restaurant: 3, name: "Breakfast" }, { id: 302, restaurant: 3, name: "Cafe Mains" }, { id: 303, restaurant: 3, name: "Bakery and Drinks" }]
    };
    const DEMO_FOODS = [
        { id: 1, restaurant: 1, category: 101, name: "Pyaaz Kachori", description: "Crisp pastry filled with spiced onion.", price: "90.00", is_available: true, is_vegetarian: true, ingredients: "wheat flour, onion, lentils, spices, oil", allergens: ["gluten"], dietary_tags: ["vegetarian"], calories: 290, protein_g: "7.00", is_local_specialty: true },
        { id: 2, restaurant: 1, category: 102, name: "Dal Baati Churma", description: "Baked wheat baati served with lentils and sweet churma.", price: "280.00", is_available: true, is_vegetarian: true, ingredients: "wheat, lentils, ghee, jaggery, spices", allergens: ["gluten", "milk"], dietary_tags: ["vegetarian"], calories: 720, protein_g: "22.00", is_local_specialty: true },
        { id: 3, restaurant: 1, category: 103, name: "Ghewar", description: "Traditional honeycomb-style sweet finished with milk solids.", price: "130.00", is_available: true, is_vegetarian: true, ingredients: "wheat flour, milk, sugar, ghee", allergens: ["gluten", "milk"], dietary_tags: ["vegetarian"], calories: 410, protein_g: "8.00", is_local_specialty: true },
        { id: 4, restaurant: 2, category: 201, name: "Vada Pav", description: "Spiced potato fritter in a soft bun with chutneys.", price: "75.00", is_available: true, is_vegetarian: true, ingredients: "potato, wheat bun, gram flour, garlic", allergens: ["gluten"], dietary_tags: ["vegetarian"], calories: 330, protein_g: "8.00", is_local_specialty: true },
        { id: 5, restaurant: 2, category: 201, name: "Kanda Poha", description: "Flattened rice cooked with onion, peanuts, turmeric and lemon.", price: "100.00", is_available: true, is_vegetarian: true, ingredients: "flattened rice, onion, peanuts, curry leaves, lemon", allergens: ["peanuts"], dietary_tags: ["vegetarian", "gluten_free"], calories: 280, protein_g: "7.00", is_local_specialty: true },
        { id: 6, restaurant: 2, category: 202, name: "Malvani Fish Curry with Rice", description: "Fish in a coconut and spice curry served with steamed rice.", price: "360.00", is_available: true, is_vegetarian: false, ingredients: "fish, coconut, rice, tamarind, spices", allergens: ["fish"], dietary_tags: ["gluten_free", "high_protein"], calories: 590, protein_g: "34.00", is_local_specialty: true },
        { id: 7, restaurant: 2, category: 203, name: "Sol Kadhi", description: "Chilled kokum and coconut drink with a gentle spice finish.", price: "90.00", is_available: true, is_vegetarian: true, ingredients: "coconut milk, kokum, garlic, coriander", allergens: [], dietary_tags: ["vegetarian", "vegan", "gluten_free"], calories: 110, protein_g: "2.00", is_local_specialty: true },
        { id: 8, restaurant: 3, category: 301, name: "Masala Dosa", description: "Crisp fermented rice and lentil crepe filled with spiced potato.", price: "150.00", is_available: true, is_vegetarian: true, ingredients: "rice, lentils, potato, onion, spices", allergens: [], dietary_tags: ["vegetarian", "vegan", "gluten_free"], calories: 390, protein_g: "11.00", is_local_specialty: true },
        { id: 9, restaurant: 3, category: 302, name: "Paneer Pepper Bowl", description: "Pepper-seasoned paneer with vegetables and steamed rice.", price: "260.00", is_available: true, is_vegetarian: true, ingredients: "paneer, rice, bell pepper, onion, spices", allergens: ["milk"], dietary_tags: ["vegetarian", "gluten_free", "high_protein"], calories: 520, protein_g: "27.00", is_local_specialty: false },
        { id: 10, restaurant: 3, category: 303, name: "Filter Coffee", description: "South Indian style coffee prepared with milk.", price: "70.00", is_available: true, is_vegetarian: true, ingredients: "coffee, milk, sugar", allergens: ["milk"], dietary_tags: ["vegetarian", "gluten_free"], calories: 120, protein_g: "4.00", is_local_specialty: true }
    ];

    function demoFallback(path) {
        const clean = path.split("?")[0];
        if (clean === "/restaurants/") {
            return { total_restaurants: DEMO_RESTAURANTS.length, restaurants: DEMO_RESTAURANTS };
        }
        let match = clean.match(/^\/restaurants\/(\d+)\/categories\/$/);
        if (match) {
            const categories = DEMO_CATEGORIES[Number(match[1])] || [];
            return { total_categories: categories.length, categories };
        }
        match = clean.match(/^\/restaurants\/(\d+)\/food-items\/$/);
        if (match) {
            const rid = Number(match[1]);
            const food_items = DEMO_FOODS.filter(item => item.restaurant === rid);
            return { total_food_items: food_items.length, food_items };
        }
        match = clean.match(/^\/restaurants\/(\d+)\/reviews\/$/);
        if (match) {
            return { total_reviews: 0, average_rating: null, reviews: [], sentiment_notice: "Demo mode: start local Django backend to submit and view live reviews." };
        }
        if (clean === "/recommendations/dishes/") {
            const query = new URLSearchParams(path.split("?")[1] || "");
            const diet = (query.get("diet") || "").toLowerCase();
            const allergies = (query.get("allergies") || "").toLowerCase().split(",").map(s => s.trim()).filter(Boolean);
            const city = (query.get("city") || "").trim().toLowerCase();
            const restaurantsById = Object.fromEntries(DEMO_RESTAURANTS.map(r => [r.id, r]));
            const filtered = DEMO_FOODS.filter(food => {
                const r = restaurantsById[food.restaurant];
                if (city && r.city.toLowerCase() !== city) return false;
                const text = (food.ingredients + " " + food.allergens.join(" ")).toLowerCase();
                if (allergies.some(a => text.includes(a))) return false;
                if (diet === "vegetarian" && !food.is_vegetarian) return false;
                if (diet === "vegan" && !food.dietary_tags.includes("vegan")) return false;
                if (diet === "gluten_free" && !food.dietary_tags.includes("gluten_free")) return false;
                if (diet === "low_calorie" && food.calories > 450) return false;
                if (diet === "high_protein" && Number(food.protein_g) < 15) return false;
                return true;
            }).map(food => ({
                ...food,
                restaurant_id: food.restaurant,
                restaurant_name: restaurantsById[food.restaurant].name,
                city: restaurantsById[food.restaurant].city
            }));
            return {
                recommendations: filtered,
                allergy_notice: "Demo mode: showing sample dishes. Confirm ingredients with the restaurant.",
                data_notice: "Start the local Django backend for live database results."
            };
        }
        return null;
    }

    async function request(path, options) {
        const requestOptions = Object.assign({}, options || {});
        const headers = Object.assign({}, requestOptions.headers || {});
        const token = localStorage.getItem(TOKEN_KEY);

        if (token) {
            headers.Authorization = "Token " + token;
        }

        if (requestOptions.body && !headers["Content-Type"]) {
            headers["Content-Type"] = "application/json";
        }

        requestOptions.headers = headers;

        let response;
        try {
            response = await fetch(API_BASE + path, requestOptions);
        } catch (error) {
            if (!requestOptions.method || requestOptions.method.toUpperCase() === "GET") {
                const fallback = demoFallback(path);
                if (fallback) return fallback;
            }
            throw new Error("Cannot connect to the backend. Check that Django is running at 127.0.0.1:8000.");
        }

        let data;
        try {
            data = await response.json();
        } catch (error) {
            data = {};
        }

        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem(TOKEN_KEY);
                localStorage.removeItem("smartdineUser");
            }

            const details = data.error || data.detail ||
                Object.entries(data).map(([field, value]) =>
                    field + ": " + (Array.isArray(value) ? value.join(", ") : value)
                ).join(" | ");
            throw new Error(details || "The backend request failed (" + response.status + ").");
        }

        return data;
    }

    function readLocalCart() {
        try {
            const cart = JSON.parse(localStorage.getItem(CART_KEY) || "[]");
            return Array.isArray(cart) ? cart : [];
        } catch (error) {
            console.error("Unable to read the saved cart:", error);
            return [];
        }
    }

    function saveLocalCart(cart) {
        localStorage.setItem(CART_KEY, JSON.stringify(cart));
    }

    function flattenCarts(data) {
        const result = [];
        (data.carts || []).forEach(cart => {
            (cart.items || []).forEach(item => {
                result.push({
                    id: item.food_item,
                    server_item_id: item.id,
                    name: item.food_name,
                    price: Number(item.price),
                    image: item.image || "",
                    restaurant_id: cart.restaurant,
                    quantity: Number(item.quantity),
                    customizations: item.customizations || []
                });
            });
        });
        return result;
    }

    async function loadCart() {
        if (!localStorage.getItem(TOKEN_KEY)) {
            return readLocalCart();
        }
        const data = await request("/cart/");
        const cart = flattenCarts(data);
        saveLocalCart(cart);
        return cart;
    }

    async function syncGuestCart() {
        const token = localStorage.getItem(TOKEN_KEY);
        if (!token) {
            return readLocalCart();
        }

        const guestCart = readLocalCart();
        let remoteCart = flattenCarts(await request("/cart/"));
        const cartKey = item => [
            String(item.id),
            JSON.stringify([...(item.customizations || [])].sort())
        ].join(":");
        const existingByFood = new Map(remoteCart.map(item => [cartKey(item), item]));

        for (const item of guestCart) {
            const existing = existingByFood.get(cartKey(item));
            const missingQuantity = Math.max(
                0,
                Number(item.quantity || 1) - Number(existing ? existing.quantity : 0)
            );
            if (missingQuantity > 0) {
                await request("/cart/add/", {
                    method: "POST",
                    body: JSON.stringify({
                        food_item_id: item.id,
                        quantity: missingQuantity,
                        customizations: item.customizations || []
                    })
                });
            }
        }

        remoteCart = flattenCarts(await request("/cart/"));
        saveLocalCart(remoteCart);
        return remoteCart;
    }

    async function addCartItem(food, restaurantId, customizations) {
        if (localStorage.getItem(TOKEN_KEY)) {
            await request("/cart/add/", {
                method: "POST",
                body: JSON.stringify({
                    food_item_id: food.id,
                    quantity: 1,
                    customizations: customizations || []
                })
            });
            return loadCart();
        }

        const cart = readLocalCart();
        const otherRestaurant = cart.find(
            item => String(item.restaurant_id) !== String(restaurantId)
        );
        if (otherRestaurant) {
            throw new Error("Please finish or clear your current restaurant cart before adding food from another restaurant.");
        }

        const selectedCustomizations = customizations || [];
        const customizationKey = values => JSON.stringify([...values].sort());
        const item = cart.find(entry =>
            String(entry.id) === String(food.id) &&
            customizationKey(entry.customizations || []) === customizationKey(selectedCustomizations)
        );
        if (item) {
            item.quantity += 1;
        } else {
            cart.push({
                id: food.id,
                name: food.name,
                price: Number(food.price),
                image: food.image || "",
                restaurant_id: restaurantId,
                quantity: 1,
                customizations: selectedCustomizations
            });
        }
        saveLocalCart(cart);
        return cart;
    }

    async function updateCartItem(item, quantity) {
        if (localStorage.getItem(TOKEN_KEY)) {
            if (!quantity) {
                await request("/cart/remove/" + item.server_item_id + "/", {
                    method: "DELETE"
                });
            } else {
                await request("/cart/update/" + item.server_item_id + "/", {
                    method: "PATCH",
                    body: JSON.stringify({ quantity: quantity })
                });
            }
            return loadCart();
        }

        const cart = readLocalCart();
        const index = cart.findIndex(entry => String(entry.id) === String(item.id));
        if (index >= 0) {
            if (quantity < 1) {
                cart.splice(index, 1);
            } else {
                cart[index].quantity = quantity;
            }
        }
        saveLocalCart(cart);
        return cart;
    }

    async function clearCart() {
        if (localStorage.getItem(TOKEN_KEY)) {
            const cart = await loadCart();
            const restaurantIds = Array.from(new Set(cart.map(item => item.restaurant_id)));
            for (const restaurantId of restaurantIds) {
                await request("/cart/clear/?restaurant_id=" + encodeURIComponent(restaurantId), {
                    method: "DELETE"
                });
            }
        }
        saveLocalCart([]);
        return [];
    }

    window.SmartDineAPI = {
        request: request,
        readLocalCart: readLocalCart,
        saveLocalCart: saveLocalCart,
        loadCart: loadCart,
        syncGuestCart: syncGuestCart,
        addCartItem: addCartItem,
        updateCartItem: updateCartItem,
        clearCart: clearCart
    };
})();
