/**
 * F1 Chatbot - Frontend Script
 * Handles user interactions, communication with the FastAPI backend,
 * and dynamic message rendering in the chat interface.
 */

// Backend API URL endpoint
const API_URL = "http://127.0.0.1:8000/api/chat";

// Select existing HTML elements by their IDs
const chatForm = document.getElementById("chat-form");
const userInput = document.getElementById("user-input");
const chatMessages = document.getElementById("chat-messages");
const sendBtn = document.getElementById("send-btn");
const chatMain = document.querySelector(".chat-main");

// Track submission state to prevent duplicate concurrent requests
let isSubmitting = false;

/**
 * Converts basic Markdown into safe HTML for chatbot responses.
 */

function formatBotMessage(text) {
  // Escape HTML first to prevent HTML injection
  let safeText = text.replace(/[&<>"']/g, (char) => {
    const entities = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    };
    return entities[char];
  });

  // Remove escaped Markdown characters
  safeText = safeText.replace(/\\([*_`#-])/g, "$1");

  // Convert Markdown headings
  safeText = safeText.replace(
    /^###\s+(.+)$/gm,
    "<h4>$1</h4>"
  );
  safeText = safeText.replace(
    /^##\s+(.+)$/gm,
    "<h3>$1</h3>"
  );
  safeText = safeText.replace(
    /^#\s+(.+)$/gm,
    "<h2>$1</h2>"
  );

  // Convert horizontal separators
  safeText = safeText.replace(/^\s*[-*_]{3,}\s*$/gm, "<hr>");

  // Convert bold text
  safeText = safeText.replace(/\*\*(.*?)\*\*/gs, "<strong>$1</strong>");

  // Convert italic text
  safeText = safeText.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");

  // Convert inline code
  safeText = safeText.replace(/`([^`]+)`/g, "<code>$1</code>");

  // Convert bullet points
  safeText = safeText.replace(/^\s*[-*]\s+(.+)$/gm, "<li>$1</li>");

  // Group consecutive list items
  safeText = safeText.replace(
    /(?:<li>.*?<\/li>\s*)+/gs,
    (list) => `<ul>${list}</ul>`
  );

  // Remove unnecessary blank lines
  safeText = safeText.replace(/\n{3,}/g, "\n\n");

  // Convert remaining line breaks
  safeText = safeText.replace(/\n/g, "<br>");

  return safeText;
}

function scrollToBottom() {
  if (chatMain) {
    chatMain.scrollTop = chatMain.scrollHeight;
  }
}

/**
 * Safely creates and appends a chat message element to the chat area.
 * Uses document.createElement and textContent to prevent unsafe HTML injection.
 *
 * @param {"user" | "bot"} sender - The origin of the message.
 * @param {string} text - The message text content.
 * @returns {HTMLDivElement} - The created message DOM node.
 */
function appendMessage(sender, text) {
  // Container div for the message
  const messageDiv = document.createElement("div");
  messageDiv.className = `message ${sender === "user" ? "user-message" : "bot-message"}`;

  // Content bubble
  const contentDiv = document.createElement("div");
  contentDiv.className = "message-content";

  // Text paragraph (textContent prevents XSS attacks)
  const paragraph = document.createElement("p");
  if (sender === "bot") {
  paragraph.innerHTML = formatBotMessage(text);
} else {
  paragraph.textContent = text;
}

  contentDiv.appendChild(paragraph);
  messageDiv.appendChild(contentDiv);
  chatMessages.appendChild(messageDiv);

  // Auto-scroll to the newly added message
  scrollToBottom();

  return messageDiv;
}

/**
 * Displays a temporary "Thinking..." placeholder message while awaiting response.
 *
 * @returns {HTMLDivElement} - The temporary loading message element.
 */
function showLoadingMessage() {
  const loadingDiv = document.createElement("div");
  loadingDiv.className = "message bot-message loading-message";

  const contentDiv = document.createElement("div");
  contentDiv.className = "message-content";

  const paragraph = document.createElement("p");
  paragraph.textContent = "Thinking...";

  contentDiv.appendChild(paragraph);
  loadingDiv.appendChild(contentDiv);
  chatMessages.appendChild(loadingDiv);

  scrollToBottom();
  return loadingDiv;
}

/**
 * Handles form submission: validates input, updates UI, and sends request to FastAPI.
 *
 * @param {SubmitEvent} event - The form submit event.
 */
async function handleFormSubmit(event) {
  event.preventDefault();

  // Prevent duplicate submissions while a request is in progress
  if (isSubmitting) {
    return;
  }

  const messageText = userInput.value.trim();

  // Ignore empty or whitespace-only messages
  if (!messageText) {
    return;
  }

  // 1. Display user's message in the chat
  appendMessage("user", messageText);

  // 2. Clear input field and set loading state
  userInput.value = "";
  isSubmitting = true;
  sendBtn.disabled = true;

  // 3. Display "Thinking..." placeholder
  const loadingElement = showLoadingMessage();

  try {
    // 4. Send request to the FastAPI backend
    const response = await fetch(API_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message: messageText }),
    });

    // 5. Check for HTTP errors
    if (!response.ok) {
      let errorMessage = `Server error (${response.status})`;
      try {
        const errorJson = await response.json();
        if (errorJson && errorJson.detail) {
          errorMessage = errorJson.detail;
        }
      } catch (_) {
        // Fallback to default status text if response is not JSON
      }
      throw new Error(errorMessage);
    }

    // 6. Parse JSON response and verify the 'reply' property
    const data = await response.json();
    if (!data || typeof data.reply !== "string") {
      throw new Error("Received an unexpected data format from the server.");
    }

    // 7. Display the assistant's reply
    appendMessage("bot", data.reply);

  } catch (error) {
    // 8. Log technical details to the console and display a friendly user-facing message
    console.error("F1 Chatbot error:", error);
    appendMessage(
      "bot",
      "Sorry, I couldn't process your request. Please check your connection and try again."
    );
  } finally {
    // 9. Remove loading message and re-enable input & send button
    if (loadingElement && loadingElement.parentNode) {
      loadingElement.remove();
    }
    isSubmitting = false;
    sendBtn.disabled = false;
    userInput.focus();
  }
}

// Attach submit event listener to the chat form
if (chatForm) {
  chatForm.addEventListener("submit", handleFormSubmit);
}
