import React from "react";

const AGENT_INFO = {
  clarity: {
    label: "Clarity Agent",
    description: "Evaluating query clarity",
    color: "#6366f1",
  },
  research: {
    label: "Research Agent",
    description: "Searching and analyzing data",
    color: "#0ea5e9",
  },
  validator: {
    label: "Validator Agent",
    description: "Assessing research quality",
    color: "#f59e0b",
  },
  synthesis: {
    label: "Synthesis Agent",
    description: "Generating response",
    color: "#10b981",
  },
};

const AGENT_ORDER = ["clarity", "research", "validator", "synthesis"];

function AgentStatusTracker({ agentTrace, isLoading }) {
  if (!isLoading && agentTrace.length === 0) return null;

  const traceSet = new Set(agentTrace);

  return (
    <div className="agent-tracker">
      <div className="tracker-header">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M13 10V3L4 14h7v7l9-11h-7z" />
        </svg>
        <span>Agent Pipeline</span>
      </div>

      <div className="tracker-agents">
        {AGENT_ORDER.map((agentKey) => {
          const info = AGENT_INFO[agentKey];
          const wasVisited = traceSet.has(agentKey);
          const visitCount = agentTrace.filter((a) => a === agentKey).length;
          const isActive =
            isLoading &&
            agentTrace.length > 0 &&
            agentTrace[agentTrace.length - 1] === agentKey;

          const pillClass = [
            "agent-pill",
            wasVisited ? "agent-visited" : "",
            isActive ? "agent-active" : "",
          ]
            .filter(Boolean)
            .join(" ");

          return (
            <div
              key={agentKey}
              className={pillClass}
              style={{
                "--agent-color": info.color,
              }}
            >
              <div className="agent-pill-dot" />
              <span className="agent-pill-label">{info.label}</span>
              {visitCount > 1 && (
                <span className="agent-pill-count">{visitCount}x</span>
              )}
            </div>
          );
        })}
      </div>

      {isLoading && agentTrace.length > 0 && (
        <div className="tracker-status">
          {AGENT_INFO[agentTrace[agentTrace.length - 1]]?.description ||
            "Processing..."}
        </div>
      )}
    </div>
  );
}

export default React.memo(AgentStatusTracker);
