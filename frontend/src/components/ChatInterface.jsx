import React, { useState, useRef, useEffect } from "react";
import MessageBubble from "./MessageBubble.jsx";

function ChatInterface({ messages, isLoading, onSendMessage, pendingClarification }) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    inputRef.current?.focus();
  }, [isLoading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;
    onSendMessage(input);
    setInput("");
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const placeholderText = pendingClarification
    ? "Type your clarification..."
    : "Ask about any company or business...";

  return (
    <div className="chat-interface">
      <div className="messages-container">
        {messages.length === 0 && (
          <div className="empty-state">
            <div className="empty-state-icon">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
              </svg>
            </div>
            <h2>Research Assistant</h2>
            <p>Ask me anything about a company or business. I will search the web, analyze the data, and give you a structured summary.</p>
            <div className="example-queries">
              <button
                className="example-query"
                onClick={() => {
                  setInput("What are Tesla's latest financial results and future plans?");
                  inputRef.current?.focus();
                }}
              >
                Tesla's latest financials
              </button>
              <button
                className="example-query"
                onClick={() => {
                  setInput("Tell me about OpenAI's recent developments and leadership");
                  inputRef.current?.focus();
                }}
              >
                OpenAI recent news
              </button>
              <button
                className="example-query"
                onClick={() => {
                  setInput("What is Nvidia's market position in the AI chip industry?");
                  inputRef.current?.focus();
                }}
              >
                Nvidia's market position
              </button>
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}

        {isLoading && (
          <div className="message-row message-row-assistant">
            <div className="message-avatar avatar-assistant">AI</div>
            <div className="message-bubble message-assistant loading-bubble">
              <div className="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <form className="input-container" onSubmit={handleSubmit}>
        <div className="input-wrapper">
          <textarea
            ref={inputRef}
            className="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={placeholderText}
            disabled={isLoading}
            rows={1}
          />
          <button
            type="submit"
            className="send-button"
            disabled={!input.trim() || isLoading}
            aria-label="Send message"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
            </svg>
          </button>
        </div>
      </form>
    </div>
  );
}

export default ChatInterface;
