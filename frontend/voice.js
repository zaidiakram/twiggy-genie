// Voice ordering with the browser's own speech features. Speech is turned into
// text and sent like a typed message, so the same guardrails apply.
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let spokenTurn = false; // was the current message spoken?
let listening = false;

// app.js calls this when Genie has finished replying
function speakReply(text) {
  if (!spokenTurn) return;
  spokenTurn = false;
  if (!window.speechSynthesis || !text) return;
  const speech = new SpeechSynthesisUtterance(text.replace(/\bRs\.? ?/g, "rupees ").replace(/ x /g, " "));
  speech.lang = "en-IN";
  speechSynthesis.speak(speech);
}

if (Recognition) {
  const mic = el("button", "Speak");
  mic.type = "button"; // must not submit the chat form
  $("composer").insertBefore(mic, $("send"));

  const recognition = new Recognition();
  recognition.lang = "en-IN";
  recognition.continuous = true; // don't stop at the first small pause
  recognition.interimResults = true; // show the words while speaking
  let heard = ""; // everything said since Speak was pressed
  let silence = null; // timer that stops the mic after a quiet gap

  mic.onclick = () => {
    if (listening) return recognition.stop();
    if (busy) return;
    window.speechSynthesis?.cancel(); // don't record Genie's own voice
    heard = "";
    recognition.start();
    listening = true;
    mic.textContent = "Stop";
  };

  recognition.onresult = (event) => {
    heard = Array.from(event.results, (result) => result[0].transcript)
      .join(" ").replace(/\s+/g, " ").trim().slice(0, 500);
    $("text").value = heard;
    clearTimeout(silence);
    silence = setTimeout(() => recognition.stop(), 2500);
  };

  recognition.onerror = (event) => {
    if (event.error === "aborted" || event.error === "no-speech") return;
    addToChat(el("div", `Voice input failed (${event.error}). You can type instead.`, "msg error"));
  };

  recognition.onend = () => {
    listening = false;
    mic.textContent = "Speak";
    clearTimeout(silence);
    if (!heard || busy || !token) return;
    $("text").value = "";
    spokenTurn = true;
    send(heard);
  };
}