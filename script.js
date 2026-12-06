const API_URL = "http://127.0.0.1:5001/foods";

const foodForm = document.getElementById("foodForm");
const foodList = document.getElementById("foodList");

let foods = [];

async function loadFoods() {
    try {
        const response = await fetch(API_URL, {
    credentials: "include"
});
        if (!response.ok) throw new Error("Could not load foods");

        const data = await response.json();

        foods = data.map(food => ({
            id: food.id,
            name: food.name,
            quantity: food.quantity,
            expiryDate: food.expiry_date
        }));

        displayFoods();

    } catch (error) {
        console.error(error);
        alert("Could not connect to FoodSaver backend. Check that Flask is running.");
    }
}

foodForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const name = document.getElementById("foodName").value;
    const quantity = document.getElementById("quantity").value;
    const expiryDate = document.getElementById("expiryDate").value;

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, quantity, expiryDate })
        });

        if (!response.ok) throw new Error("Could not save food");

        foodForm.reset();
        await loadFoods();

    } catch (error) {
        console.error(error);
        alert("Food could not be saved. Please try again.");
    }
});

function displayFoods() {
    foodList.innerHTML = "";

    foods.forEach(function(food) {
        const today = new Date();
        today.setHours(0, 0, 0, 0);

        const expiry = new Date(food.expiryDate + "T00:00:00");
        const daysLeft = Math.round(
            (expiry - today) / (1000 * 60 * 60 * 24)
        );

        let status;

        if (daysLeft < 0) {
            status = "Expired";
        } else if (daysLeft <= 3) {
            status = "Expiring Soon";
        } else {
            status = "Fresh";
        }

        const row = document.createElement("tr");

        const nameCell = document.createElement("td");
        nameCell.textContent = food.name;

        const quantityCell = document.createElement("td");
        quantityCell.textContent = food.quantity;

        const expiryCell = document.createElement("td");
        expiryCell.textContent = food.expiryDate;

        const statusCell = document.createElement("td");
        statusCell.textContent = status;

        statusCell.className =
            status === "Fresh" ? "status-fresh" :
            status === "Expiring Soon" ? "status-expiring" :
            "status-expired";

        row.append(nameCell, quantityCell, expiryCell, statusCell);

        const editCell = document.createElement("td");
        const editButton = document.createElement("button");
        editButton.textContent = "Edit";

        editButton.onclick = async function() {
            const newName = prompt("Enter food name:", food.name);
            if (newName === null) return;

            const newQuantity = prompt("Enter quantity:", food.quantity);
            if (newQuantity === null) return;

            const newExpiry = prompt(
                "Enter expiry date (YYYY-MM-DD):",
                food.expiryDate
            );
            if (newExpiry === null) return;

            if (!newName.trim() || !newQuantity.trim() || !newExpiry.trim()) {
                alert("Please enter all food details.");
                return;
            }

            try {
                const response = await fetch(`${API_URL}/${food.id}`, {
                    method: "PUT",
                    credentials: "include",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        name: newName,
                        quantity: newQuantity,
                        expiryDate: newExpiry
                    })
                });

                if (!response.ok) throw new Error("Update failed");

                await loadFoods();

            } catch (error) {
                console.error(error);
                alert("Could not update food.");
            }
        };

        editCell.appendChild(editButton);
        row.appendChild(editCell);

        const deleteCell = document.createElement("td");
        const deleteButton = document.createElement("button");
        deleteButton.textContent = "Delete";

        deleteButton.onclick = async function() {
            if (!confirm("Delete " + food.name + "?")) return;

            try {
                const response = await fetch(`${API_URL}/${food.id}`, {
        method: "DELETE",
        credentials: "include"
    });

                if (!response.ok) throw new Error("Delete failed");

                await loadFoods();

            } catch (error) {
                console.error(error);
                alert("Could not delete food.");
            }
        };

        deleteCell.appendChild(deleteButton);
        row.appendChild(deleteCell);

        foodList.appendChild(row);
    });

    updateDashboard();
    showExpiryAlerts();
}

function updateDashboard() {
    let total = foods.length;
    let expiring = 0;
    let expired = 0;
    let fresh = 0;

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    foods.forEach(function(food) {
        const expiry = new Date(food.expiryDate + "T00:00:00");

        const daysLeft = Math.round(
            (expiry - today) / (1000 * 60 * 60 * 24)
        );

        if (daysLeft < 0) {
            expired++;
        } else if (daysLeft <= 3) {
            expiring++;
        } else {
            fresh++;
        }
    });

    document.getElementById("totalCount").innerText = total;
    document.getElementById("expiringCount").innerText = expiring;
    document.getElementById("expiredCount").innerText = expired;
    document.getElementById("freshReport").innerText = fresh;
    document.getElementById("soonReport").innerText = expiring;
    document.getElementById("expiredReport").innerText = expired;
}

const donationForm = document.getElementById("donationForm");
const donationList = document.getElementById("donationList");

async function loadDonations() {
    try {
        const response = await fetch("http://127.0.0.1:5001/donations", {
    credentials: "include"
});
        if (!response.ok) throw new Error("Could not load donations");

        const donations = await response.json();

        donationList.innerHTML = "";

        donations.forEach(function(item) {
            const donation = document.createElement("p");

            donation.textContent =
                item.food_name + " - " +
                item.quantity + " - Pickup: " +
                item.location;

            donationList.appendChild(donation);
        });

    } catch (error) {
        console.error(error);
    }
}

donationForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const foodName = document.getElementById("donationFood").value;
    const quantity = document.getElementById("donationQuantity").value;
    const location = document.getElementById("donationLocation").value;

    try {
        const response = await fetch("http://127.0.0.1:5001/donations", {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                foodName: foodName,
                quantity: quantity,
                location: location
            })
        });

        if (!response.ok) throw new Error("Could not save donation");

        donationForm.reset();
        await loadDonations();

    } catch (error) {
        console.error(error);
        alert("Donation could not be saved. Please try again.");
    }
});

loadDonations();

function showExpiryAlerts() {
    const alertBox = document.getElementById("expiryAlerts");
    alertBox.innerHTML = "";

    foods.forEach(function(food) {
        const today = new Date();
        today.setHours(0, 0, 0, 0);

        const expiry = new Date(food.expiryDate + "T00:00:00");

        const daysLeft = Math.round(
            (expiry - today) / (1000 * 60 * 60 * 24)
        );

        if (daysLeft < 0) {
            alertBox.innerHTML +=
                "⚠️ " + food.name + " has expired!<br>";
        } else if (daysLeft <= 3) {
            alertBox.innerHTML +=
                "🔔 " + food.name + " is expiring soon!<br>";
        }
    });
}

loadFoods();