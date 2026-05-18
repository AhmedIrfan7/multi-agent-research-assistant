import React from "react";
import ChatInterface from "./components/ChatInterface.jsx";
import AgentStatusTracker from "./components/AgentStatusTracker.jsx";
import { useChat } from "./hooks/useChat.js";

function App() {
  const {
    messages,
    isLoading,
    error,
    agentTrace,
    sendMessage,
    resetConversation,
    pendingClarification,
  } = useChat();

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-left">
          <div className="logo">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="3" />
              <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
            </svg>
          </div>
          <div className="header-title">
            <h1>Research Assistant</h1>
            <span className="header-subtitle">Multi-Agent Business Intelligence</span>
          </div>
        </div>
        <div className="header-right">
          {messages.length > 0 && (
            <button
              className="reset-button"
              onClick={resetConversation}
              title="Start new conversation"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 12a9 9 0 019-9 9.75 9.75 0 016.74 2.74L21 8" />
                <path d="M21 3v5h-5" />
                <path d="M21 12a9 9 0 01-9 9 9.75 9.75 0 01-6.74-2.74L3 16" />
                <path d="M3 21v-5h5" />
              </svg>
              New Chat
            </button>
          )}
        </div>
      </header>

      <AgentStatusTracker agentTrace={agentTrace} isLoading={isLoading} />

      <main className="app-main">
        <ChatInterface
          messages={messages}
          isLoading={isLoading}
          onSendMessage={sendMessage}
          pendingClarification={pendingClarification}
        />
      </main>
    </div>
  );
}

export default App;
