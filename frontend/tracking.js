// Live order tracking: the server pushes status changes, and they appear in the chat.
const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"];
const STEP_TEXT = {
  ACCEPTED: "was accepted by the restaurant",
  PREPARING: "is being prepared",
  OUT_FOR_DELIVERY: "is out for delivery",
  DELIVERED: "has been delivered",
  CANCELLED: "was cancelled",
};
const lastStep = {}; // order id -> newest status already seen
let watching = null; // order id of the open stream

// Writes a chat line when an order moves forward. Returns true if it did.
function announce(id, status) {
  const before = lastStep[id];
  if (before !== undefined && STEPS.indexOf(status) <= STEPS.indexOf(before)) return false;
  lastStep[id] = status;
  if (before === undefined) return false; // first look at this order: nothing changed yet
  addToChat(el("div", `Order #${id} ${STEP_TEXT[status]}.`, "tool"));
  return true;
}

// fetch is used, not EventSource, because EventSource cannot send the token
async function watchOrder(id) {
  watching = id;
  const owner = token;
  let endedNormally = false;
  try {
    const response = await fetch(`/api/orders/${id}/events`, { headers: { Authorization: "Bearer " + owner } });
    if (!response.ok) return;
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      if (token !== owner || watching !== id) return reader.cancel(); // logged out or newer order
      buffer += chunk.value;
      const parts = buffer.split("\n\n");
      buffer = parts.pop();
      for (const part of parts) {
        if (announce(id, JSON.parse(part.slice("data: ".length)).status)) refreshOrder();
      }
    }
    endedNormally = true;
  } catch {
    // connection lost: the 10 second refresh in app.js will start watching again
  } finally {
    if (watching === id) watching = null;
    if (endedNormally && token === owner) refreshOrder(); // reconnects if still on the way
  }
}

// app.js calls this every time it loads the latest order
function trackOrder(order) {
  announce(order.order_id, order.status);
  const finished = order.status === "DELIVERED" || order.status === "CANCELLED";
  if (!finished && watching !== order.order_id) watchOrder(order.order_id);
}