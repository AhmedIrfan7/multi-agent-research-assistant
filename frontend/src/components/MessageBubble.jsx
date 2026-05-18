import React, { useState, useCallback } from "react";
import ReactMarkdown from "react-markdown";

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      document.body.removeChild(textarea);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }, [text]);

  return (
    <button
      className={`copy-button ${copied ? "copy-success" : ""}`}
      onClick={handleCopy}
      title={copied ? "Copied!" : "Copy message"}
      aria-label={copied ? "Copied to clipboard" : "Copy message to clipboard"}
    >
      {copied ? (
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
          <path d="M20 6L9 17l-5-5" />
        </svg>
      ) : (
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
          <path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
        </svg>
      )}
    </button>
  );
}

function MessageBubble({ message }) {
  const { role, content, isClarification, isError } = message;

  const bubbleClass = [
    "message-bubble",
    `message-${role}`,
    isClarification ? "message-clarification" : "",
    isError ? "message-error" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const avatarLabel =
    role === "user" ? "You" : role === "assistant" ? "AI" : "Sys";

  const avatarClass = `message-avatar avatar-${role}`;

  const showCopy = role === "user" || role === "assistant";

  return (
    <div className={`message-row message-row-${role}`}>
      {role !== "user" && <div className={avatarClass}>{avatarLabel}</div>}
      <div className={`bubble-wrapper bubble-wrapper-${role}`}>
        <div className={bubbleClass}>
          {isClarification && (
            <div className="clarification-badge">Clarification Needed</div>
          )}
          {isError ? (
            <div className="error-content">{content}</div>
          ) : role === "assistant" ? (
            <ReactMarkdown
              components={{
                h1: ({ children }) => (
                  <h3 className="md-heading">{children}</h3>
                ),
                h2: ({ children }) => (
                  <h4 className="md-heading">{children}</h4>
                ),
                h3: ({ children }) => (
                  <h5 className="md-heading">{children}</h5>
                ),
                p: ({ children }) => <p className="md-paragraph">{children}</p>,
                ul: ({ children }) => <ul className="md-list">{children}</ul>,
                ol: ({ children }) => <ol className="md-list">{children}</ol>,
                li: ({ children }) => (
                  <li className="md-list-item">{children}</li>
                ),
                strong: ({ children }) => (
                  <strong className="md-bold">{children}</strong>
                ),
                code: ({ inline, children }) =>
                  inline ? (
                    <code className="md-inline-code">{children}</code>
                  ) : (
                    <pre className="md-code-block">
                      <code>{children}</code>
                    </pre>
                  ),
              }}
            >
              {content}
            </ReactMarkdown>
          ) : (
            <p>{content}</p>
          )}
        </div>
        {showCopy && <CopyButton text={content} />}
      </div>
      {role === "user" && <div className={avatarClass}>{avatarLabel}</div>}
    </div>
  );
}

export default React.memo(MessageBubble);
