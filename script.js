const API = "https://device-hub-backend-jygn.onrender.com";

const loginForm = document.getElementById("loginForm");
const adminSecret = document.getElementById("adminSecret");
const loginBox = document.getElementById("loginBox");
const dashboardBox = document.getElementById("dashboardBox");
const loginMessage = document.getElementById("loginMessage");
const requestList = document.getElementById("requestList");

let csrfToken = "";

async function api(path, options = {}) {
  const response = await fetch(API + path, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      ...(options.headers || {})
    }
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.error || "Request failed");
  }

  return data;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  loginMessage.textContent = "Logging in...";

  try {
    const result = await api("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({
        secret: adminSecret.value
      })
    });

    csrfToken = result.csrf_token;
    adminSecret.value = "";

    loginBox.hidden = true;
    dashboardBox.hidden = false;

    loginMessage.textContent = "";
    await loadRequests();

  } catch (error) {
    loginMessage.textContent = error.message;
  }
});

async function loadRequests() {
  requestList.textContent = "Loading requests...";

  try {
    const data = await api("/api/admin/requests");
    requestList.replaceChildren();

    if (!data.requests.length) {
      requestList.textContent = "কোনো Connection Request নেই।";
      return;
    }

    data.requests.forEach((item) => {
      const card = document.createElement("article");
      card.className = "request-card";

      const name = document.createElement("h3");
      name.textContent = item.device_name;

      const status = document.createElement("p");
      status.textContent = "Status: " + item.status;

      const date = document.createElement("small");
      date.textContent = new Date(item.created_at).toLocaleString();

      card.append(name, status, date);

      if (item.status === "pending") {
        const allow = document.createElement("button");
        allow.className = "primary";
        allow.textContent = "Allow";

        allow.addEventListener("click", () => {
          decideRequest(item.id, "approved");
        });

        const deny = document.createElement("button");
        deny.className = "secondary";
        deny.textContent = "Deny";

        deny.addEventListener("click", () => {
          decideRequest(item.id, "denied");
        });

        card.append(allow, deny);
      }

      requestList.append(card);
    });

  } catch (error) {
    requestList.textContent = error.message;
  }
}

async function decideRequest(id, decision) {
  try {
    await api(`/api/admin/requests/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision })
    });

    await loadRequests();

  } catch (error) {
    alert(error.message);
  }
}

document.getElementById("refreshRequests")
  .addEventListener("click", loadRequests);

document.getElementById("logoutButton")
  .addEventListener("click", async () => {
    try {
      await api("/api/admin/logout", {
        method: "POST",
        body: JSON.stringify({})
      });

      csrfToken = "";
      dashboardBox.hidden = true;
      loginBox.hidden = false;
      loginMessage.textContent = "Logged out successfully.";

    } catch (error) {
      alert(error.message);
    }
  });

function openAddMessage() {
  alert("Device pairing feature পরবর্তী ধাপে যুক্ত হবে।");
}

document.getElementById("addDevice")
  .addEventListener("click", openAddMessage);

document.getElementById("emptyAdd")
  .addEventListener("click", openAddMessage);
      
