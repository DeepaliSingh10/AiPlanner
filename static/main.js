document.addEventListener('DOMContentLoaded', () => {

  // 🟦 Add More Task Logic
  const addTaskButton = document.getElementById('addTaskButton');
  let currentTaskIndex = 4;
  const maxTasks = 10;

  addTaskButton?.addEventListener('click', () => {
    if (currentTaskIndex <= maxTasks) {
      const row = document.getElementById(`task-row-${currentTaskIndex}`);
      if (row) row.classList.remove('hidden-task');
      currentTaskIndex++;
      if (currentTaskIndex > maxTasks) addTaskButton.style.display = 'none';
    }
  });

  // 🗓️ Calendar Add Plan
  const planDate = document.getElementById('plan-date');
  const planDesc = document.getElementById('plan-desc');
  const addPlanBtn = document.getElementById('add-plan');
  const calendarList = document.getElementById('calendar-list');
  addPlanBtn?.addEventListener('click', () => {
    const date = planDate.value;
    const desc = planDesc.value.trim();
    if (!date || !desc) return alert('Select a date and enter a plan.');
    fetch('/calendar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ date, desc })
    })
      .then(r => r.json())
      .then(d => {
        if (d.success) {
          const li = document.createElement('li');
          li.textContent = `${date} — ${desc}`;
          calendarList.appendChild(li);
          planDate.value = '';
          planDesc.value = '';
        }
      });
  });

  // 🕹️ Chatbox
  const chatIcon = document.getElementById("chat-icon");
  const chatBox = document.getElementById("chatbox");
  const closeChat = document.getElementById("close-chat");
  const chatInput = document.getElementById("chat-text");
  const chatMessages = document.getElementById("chat-messages");
  const sendChat = document.getElementById("send-chat");

  if (chatIcon) chatIcon.addEventListener("click", () => {
    chatBox.style.display = "flex";
  });
  if (closeChat) closeChat.addEventListener("click", () => {
    chatBox.style.display = "none";
  });

  function appendMessage(text, sender) {
    const msg = document.createElement("div");
    msg.classList.add("chat-msg", sender === "user" ? "chat-user" : "chat-bot");
    msg.textContent = text;
    chatMessages.appendChild(msg);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  sendChat?.addEventListener("click", async () => {
    const text = chatInput.value.trim();
    if (!text) return;
    appendMessage(text, "user");
    chatInput.value = "";
    const typingMsg = document.createElement("div");
    typingMsg.classList.add("chat-msg", "chat-bot");
    typingMsg.textContent = "🤖 Typing...";
    chatMessages.appendChild(typingMsg);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text })
    });
    const data = await res.json();
    typingMsg.remove();
    appendMessage(data.reply, "bot");
  });

  // 🌗 Dark / Light Mode Toggle
  const modeToggle = document.getElementById("mode-toggle");
  if (modeToggle) {
    const mode = localStorage.getItem("theme");
    if (mode === "dark") document.body.classList.add("dark");
    modeToggle.textContent = document.body.classList.contains("dark") ? "☀️ Light Mode" : "🌙 Dark Mode";

    modeToggle.addEventListener("click", () => {
      document.body.classList.toggle("dark");
      const isDark = document.body.classList.contains("dark");
      localStorage.setItem("theme", isDark ? "dark" : "light");
      modeToggle.textContent = isDark ? "☀️ Light Mode" : "🌙 Dark Mode";
    });
  }

  // 🚪 Logout
  const logoutBtn = document.getElementById("logout-btn");
  logoutBtn?.addEventListener("click", () => {
    if (confirm("Logout from Planner?")) window.location.href = "/";
  });
});
