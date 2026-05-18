import { useState, useCallback, useRef } from "react";

const API_BASE = "/api";
const REQUEST_TIMEOUT_MS = 130000;

function getReadableError(err) {
  if (err.name === "AbortError") {
    return "The request timed out. The agents may be processing a complex query. Please try again or simplify your question.";
  }
  if (err instanceof TypeError && err.message === "Failed to fetch") {
    return "Cannot connect to the server. Please make sure the backend is running on port 8000.";
  }
  return err.message || "An unexpected error occurred. Please try again.";
}

export function useChat() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [agentTrace, setAgentTrace] = useState([]);
  const [activeAgent, setActiveAgent] = useState(null);

  const threadIdRef = useRef(null);
  const pendingClarificationRef = useRef(false);
  const abortControllerRef = useRef(null);
  const streamingMsgIdRef = useRef(null);

  const addMessage = useCallback((role, content, meta = {}) => {
    const id = Date.now() + Math.random();
    setMessages((prev) => [
      ...prev,
      {
        id,
        role,
        content,
        timestamp: new Date().toISOString(),
        ...meta,
      },
    ]);
    return id;
  }, []);

  const updateMessage = useCallback((id, content) => {
    setMessages((prev) =>
      prev.map((msg) => (msg.id === id ? { ...msg, content } : msg))
    );
  }, []);

  const sendMessage = useCallback(
    async (text) => {
      if (!text.trim() || isLoading) return;

      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      const controller = new AbortController();
      abortControllerRef.current = controller;

      const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

      const userMessage = text.trim();
      addMessage("user", userMessage);
      setIsLoading(true);
      setError(null);
      setActiveAgent("clarity");

      const isClarification = pendingClarificationRef.current;
      pendingClarificationRef.current = false;

      let streamedText = "";
      let msgId = null;

      try {
        const response = await fetch(`${API_BASE}/chat/stream`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: userMessage,
            thread_id: threadIdRef.current,
            is_clarification_response: isClarification,
          }),
          signal: controller.signal,
        });

        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}));
          throw new Error(
            errorData.detail || `Server error: ${response.status}`
          );
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const raw = line.slice(6);
              let event;
              try {
                event = JSON.parse(raw);
              } catch {
                continue;
              }

              switch (event.type) {
                case "agent":
                  if (event.thread_id) {
                    threadIdRef.current = event.thread_id;
                  }
                  setActiveAgent(event.agent);
                  setAgentTrace((prev) => {
                    if (prev[prev.length - 1] !== event.agent) {
                      return [...prev, event.agent];
                    }
                    return prev;
                  });
                  break;

                case "chunk":
                  if (!msgId) {
                    msgId = addMessage("assistant", event.content);
                    streamingMsgIdRef.current = msgId;
                    streamedText = event.content;
                  } else {
                    streamedText += event.content;
                    updateMessage(msgId, streamedText);
                  }
                  break;

                case "clarification":
                  threadIdRef.current = event.thread_id;
                  pendingClarificationRef.current = true;
                  if (event.agent_trace) setAgentTrace(event.agent_trace);
                  addMessage("assistant", event.question, {
                    isClarification: true,
                  });
                  break;

                case "done":
                  threadIdRef.current = event.thread_id;
                  if (event.agent_trace) setAgentTrace(event.agent_trace);
                  if (!msgId && event.response) {
                    addMessage("assistant", event.response);
                  }
                  break;

                case "error":
                  threadIdRef.current = event.thread_id;
                  setError(event.message);
                  addMessage("system", event.message, { isError: true });
                  break;
              }
            }
          }
        }
      } catch (err) {
        const errorMsg = getReadableError(err);
        setError(errorMsg);
        addMessage("system", errorMsg, { isError: true });
      } finally {
        clearTimeout(timeoutId);
        abortControllerRef.current = null;
        streamingMsgIdRef.current = null;
        setIsLoading(false);
        setActiveAgent(null);
      }
    },
    [isLoading, addMessage, updateMessage]
  );

  const resetConversation = useCallback(() => {
    setMessages([]);
    setError(null);
    setAgentTrace([]);
    setActiveAgent(null);
    threadIdRef.current = null;
    pendingClarificationRef.current = false;
  }, []);

  return {
    messages,
    isLoading,
    error,
    agentTrace,
    activeAgent,
    sendMessage,
    resetConversation,
    threadId: threadIdRef.current,
    pendingClarification: pendingClarificationRef.current,
  };
}
