const API = "https://device-hub-backend-jygn.onrender.com";

const $ = (id) => document.getElementById(id);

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
    throw new Error(data.error || `HTTP ${response.status}`);
  }

  return data;
}


// PUBLIC CONNECTION REQUEST

$("connectionRequestForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const deviceName = $("requestDeviceName").value.trim();
  const consent = $("requestConsent").checked;
  const message = $("requestMessage");
  const button = event.submitter;

  if (!deviceName) {
    message.textContent = "Device Name লিখুন।";
    return;
  }

  if (!consent) {
    message.textContent = "ডিভাইস মালিকের সম্মতি প্রয়োজন।";
    return;
  }

  button.disabled = true;
  message.textContent = "Request পাঠানো হচ্ছে...";

  try {
    const result = await api("/api/requests", {
      method: "POST",
      body: JSON.stringify({
        device_name: deviceName,
        consent: true
      })
    });

    message.textContent =
      `Request সফল হয়েছে! Request ID: ${result.id} | Status: ${result.status}`;

    $("connectionRequestForm").reset();

  } catch (error) {
    message.textContent = "সমস্যা: " + error.message;
  } finally {
    button.disabled = false;
  }
});


// ADMIN LOGIN

$("loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const message = $("loginMessage");
  const button = event.submitter;
  const secret = $("adminSecret").value;

  button.disabled = true;
  message.textContent = "Login হচ্ছে...";

  try {
    const result = await api("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({
        secret: secret
      })
    });

    csrfToken = result.csrf_token;
    $("adminSecret").value = "";

    $("loginBox").hidden = true;
    $("dashboardBox").hidden = false;

    message.textContent = "";

    await loadRequests();

  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});


// LOAD REQUESTS

async function loadRequests() {
  const list = $("requestList");
  list.textContent = "অনুরোধ লোড হচ্ছে...";

  try {
    const data = await api("/api/admin/requests");

    list.replaceChildren();

    if (!data.requests || data.requests.length === 0) {
      list.textContent = "এখনো কোনো Connection Request আসেনি।";
      return;
    }

    data.requests.forEach((item) => {
      const card = document.createElement("article");
      card.className = "request-card";

      const name = document.createElement("h3");
      name.textContent = item.device_name;

      const status = document.createElement("p");
      status.textContent = "Status: " + item.status;
      status.className = "status " + item.status;

      const id = document.createElement("small");
      id.textContent = "Request ID: " + item.id;

      const date = document.createElement("small");
      date.textContent = new Date(item.created_at).toLocaleString();

      card.append(name, status, id, date);

      if (item.status === "pending") {
        const buttons = document.createElement("div");
        buttons.className = "actions";

        const allow = document.createElement("button");
        allow.type = "button";
        allow.className = "primary";
        allow.textContent = "Allow";

        allow.addEventListener("click", () => {
          decideRequest(item.id, "approved");
        });

        const deny = document.createElement("button");
        deny.type = "button";
        deny.className = "danger";
        deny.textContent = "Deny";

        deny.addEventListener("click", () => {
          decideRequest(item.id, "denied");
        });

        buttons.append(allow, deny);
        card.append(buttons);
      }

      list.append(card);
    });

  } catch (error) {
    list.textContent = "সমস্যা: " + error.message;

    if (error.message === "Unauthorized") {
      csrfToken = "";
      $("dashboardBox").hidden = true;
      $("loginBox").hidden = false;
      $("loginMessage").textContent = "আবার Admin Login করুন।";
    }
  }
}


// APPROVE OR DENY

async function decideRequest(id, decision) {
  const confirmed = confirm(
    decision === "approved"
      ? "এই Connection Request অনুমোদন করবেন?"
      : "এই Connection Request প্রত্যাখ্যান করবেন?"
  );

  if (!confirmed) return;

  try {
    await api(`/api/admin/requests/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({
        decision: decision
      })
    });

    await loadRequests();

  } catch (error) {
    alert("সমস্যা: " + error.message);
  }
}


// REFRESH

$("refreshRequests").addEventListener("click", loadRequests);


// LOGOUT

$("logoutButton").addEventListener("click", async () => {
  try {
    await api("/api/admin/logout", {
      method: "POST",
      body: JSON.stringify({})
    });

    csrfToken = "";

    $("dashboardBox").hidden = true;
    $("loginBox").hidden = false;
    $("loginMessage").textContent = "Logout সফল হয়েছে।";

  } catch (error) {
    alert("Logout সমস্যা: " + error.message);
  }
});

