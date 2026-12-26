// Twiggy Genie web page. Text from the server is always added with textContent,
// so restaurant data can never run as HTML.
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];
const TOOL_LABELS = {
  search_restaurants: "Searching restaurants",
  get_menu: "Reading the menu",
  add_to_cart: "Updating the cart",
  view_cart: "Checking the cart",
  preview_order: "Preparing the preview",
  place_order: "Placing the order",
  track_order: "Tracking the order",
  cancel_order: "Cancelling the order",
};
const $ = (id) => document.getElementById(id);
const form = $("account");

let token = localStorage.getItem("token");
let mode = "signup"; // signup, login or profile
let history = [];
let pending = null; // preview waiting for "yes"
let busy = false;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function api(path, method = "GET", body) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = "Bearer " + token;
  const response = await fetch("/api" + path, { method, headers, body: body && JSON.stringify(body) });
  if (response.status === 401 && token) logout();
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(", ") : data.detail;
    throw new Error(detail || "Something went wrong");
  }
  return data;
}

// ---- Account and profile ----

for (const name of ALLERGENS) {
  const label = el("label");
  const box = el("input");
  box.type = "checkbox";
  box.name = "allergens";
  box.value = name;
  label.append(box, " " + name.replace("_", " "));
  $("allergens").append(label);
}

function showForm(next) {
  mode = next;
  const titles = { signup: "Create account", login: "Log in", profile: "Your profile" };
  const switches = { signup: "I already have an account", login: "Create a new account", profile: "Back" };
  $("form-title").textContent = titles[mode];
  $("form-submit").textContent = mode === "profile" ? "Save" : titles[mode];
  $("form-switch").textContent = switches[mode];
  $("form-error").textContent = "";
  // Disabled fields are hidden and are not validated by the browser
  for (const [id, off] of [["login-fields", mode === "profile"], ["profile-fields", mode === "login"]]) {
    $(id).hidden = off;
    $(id).querySelectorAll("input, select").forEach((field) => (field.disabled = off));
  }
  form.hidden = false;
  $("app").hidden = true;
}

function showApp() {
  form.hidden = true;
  $("app").hidden = false;
  $("nav").hidden = false;
  refreshCart();
  refreshOrder();
}

function logout() {
  localStorage.removeItem("token");
  token = null;
  history = [];
  pending = null;
  $("messages").replaceChildren();
  $("yes").hidden = true;
  $("nav").hidden = true;
  form.reset();
  showForm("login");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const profile = {
    address: data.get("address"),
    city: data.get("city"),
    diet: data.get("diet"),
    allergens: data.getAll("allergens"),
    budget: Number(data.get("budget")) || null,
  };
  const login = { email: data.get("email"), password: data.get("password") };
  try {
    if (mode === "profile") {
      await api("/profile", "PUT", profile);
      pending = null;
      $("yes").hidden = true;
    } else {
      const body = mode === "signup" ? { ...profile, ...login } : login;
      token = (await api("/" + mode, "POST", body)).token;
      localStorage.setItem("token", token);
      form.reset();
    }
    showApp();
  } catch (error) {
    $("form-error").textContent = error.message;
  }
});

$("form-switch").onclick = () => {
  if (mode === "profile") showApp();
  else showForm(mode === "signup" ? "login" : "signup");
};

$("logout").onclick = logout;

$("edit-profile").onclick = async () => {
  if (busy) return;
  const profile = await api("/profile");
  showForm("profile");
  for (const name of ["address", "city", "diet", "budget"]) form.elements[name].value = profile[name] ?? "";
  form.querySelectorAll("[name=allergens]").forEach((box) => (box.checked = profile.allergens.includes(box.value)));
};

// ---- Cart and order panels ----

async function changeCart(dishId, quantity) {
  if (busy) return;
  try {
    await api("/cart/items", "POST", { dish_id: dishId, quantity });
    pending = null; // the old preview no longer matches the cart
    $("yes").hidden = true;
  } catch (error) {
    alert(error.message);
  }
  refreshCart();
}

async function refreshCart() {
  const cart = await api("/cart").catch(() => null);
  if (!cart) return;
  const box = $("cart");
  if (!cart.items.length) return box.replaceChildren(el("p", "Your cart is empty."));
  box.replaceChildren(el("p", cart.restaurant_name));
  for (const item of cart.items) {
    const line = el("div", undefined, "line");
    const minus = el("button", "-");
    const plus = el("button", "+");
    minus.onclick = () => changeCart(item.dish_id, -1);
    plus.onclick = () => changeCart(item.dish_id, 1);
    line.append(el("span", `${item.quantity} x ${item.name}`), el("span", `\u20b9${item.line_total}`), minus, plus);
    box.append(line);
  }
  box.append(el("strong", `Total \u20b9${cart.total}, about ${cart.eta_minutes} min`));
}

async function refreshOrder() {
  if (!token) return;
  const order = await api("/orders/latest").catch(() => null);
  const box = $("order");
  if (!order) return box.replaceChildren(el("p", "No orders yet."));
  if (window.trackOrder) trackOrder(order);
  box.replaceChildren(
    el("p", `#${order.order_id}: ${order.status.replaceAll("_", " ")}`),
    el("p", order.items.map((i) => `${i.quantity} x ${i.name}`).join(", ")),
    el("strong", `\u20b9${order.total}`)
  );
  if (order.status === "PLACED" || order.status === "ACCEPTED") {
    const cancel = el("button", "Cancel order", "plain");
    cancel.onclick = async () => {
      await api(`/orders/${order.order_id}/cancel`, "POST").catch((error) => alert(error.message));
      refreshOrder();
    };
    box.append(cancel);
  }
}

setInterval(() => {
  if (!$("app").hidden) refreshOrder();
}, 10000);

// ---- Chat ----

function addToChat(node) {
  $("messages").append(node);
  $("messages").scrollTop = $("messages").scrollHeight;
  return node;
}

function setBusy(value) {
  busy = value;
  $("send").disabled = value;
  $("yes").disabled = value;
}

// One collapsible line per tool call: what was asked and what came back
function addTool(event) {
  const details = el("details", undefined, "tool");
  details.append(el("summary", `${TOOL_LABELS[event.name] || event.name}...`), el("pre", `${event.name}(${JSON.stringify(event.args)})`));
  return addToChat(details);
}

function finishTool(details, event) {
  const label = TOOL_LABELS[event.name] || event.name;
  details.firstChild.textContent = `${label}: ${event.ok ? "done" : "failed"}`;
  details.append(el("pre", JSON.stringify(event.result).slice(0, 1500)));
  if (event.ok && (event.name === "add_to_cart" || event.name === "place_order")) refreshCart();
}

async function send(text) {
  if (busy || !text.trim()) return;
  setBusy(true);
  const previous = pending;
  pending = null;
  $("yes").hidden = true;
  addToChat(el("div", text, "msg user"));
  history.push({ role: "user", content: text });
  const thinking = addToChat(el("div", "Thinking...", "tool"));
  let reply = "", bubble = null, tool = null, failed = false, done = false;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
      body: JSON.stringify({ messages: history.slice(-30), pending: previous }),
    });
    if (response.status === 401) return logout();
    if (!response.ok) throw new Error("Genie could not answer. Please try again.");

    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += chunk.value;
      const parts = buffer.split("\n\n");
      buffer = parts.pop(); // keep the unfinished part
      for (const part of parts) {
        const event = JSON.parse(part.slice("data: ".length));
        thinking.remove();
        if (event.type === "text") {
          if (!bubble) bubble = addToChat(el("div", "", "msg"));
          reply += event.delta;
          bubble.textContent = reply;
          $("messages").scrollTop = $("messages").scrollHeight;
        } else if (event.type === "tool") {
          tool = addTool(event);
          bubble = null;
        } else if (event.type === "tool_result") {
          finishTool(tool, event);
        } else if (event.type === "pending") {
          pending = event.pending;
        } else if (event.type === "error") {
          failed = true;
          addToChat(el("div", event.message, "msg error"));
        } else if (event.type === "done") {
          done = true;
        }
      }
    }
    if (!done) throw new Error("The connection was lost. Check your cart and order, then try again.");
  } catch (error) {
    failed = true;
    addToChat(el("div", error.message, "msg error"));
  }

  thinking.remove();
  if (failed && !reply) {
    history.pop(); // the message can be sent again
    pending = previous;
  } else {
    history.push({ role: "assistant", content: (reply || "Done.").slice(0, 4000) });
  }
  $("yes").hidden = !pending;
  if (window.speakReply) speakReply(reply);
  setBusy(false);
  refreshCart();
  refreshOrder();
}

$("composer").addEventListener("submit", (event) => {
  event.preventDefault();
  if (busy) return;
  const text = $("text").value;
  $("text").value = "";
  send(text);
});

$("yes").onclick = () => send("yes");

if (token) showApp();
else showForm("signup");