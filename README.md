# Multi-Agent Research Assistant

A full-stack AI research assistant that uses a pipeline of four specialized LangGraph agents to answer business and company research questions. Responses stream live to the browser as they are generated.

## Features

- **4 specialized agents** working in a coordinated pipeline: Clarity, Research, Validator, and Synthesis
- **Live streaming responses** via Server-Sent Events so the answer appears word by word as Claude generates it
- **Human-in-the-loop clarification** when a query is ambiguous, the graph pauses and asks the user before continuing
- **Multi-turn conversation** with full history preserved across follow-up questions
- **Conditional routing** between agents based on confidence scores and validation results
- **Copy button** on every message
- **Agent pipeline tracker** in the UI showing which agent is active at any moment

## Architecture

```
User Query
    |
    v
[Clarity Agent] -- evaluates if the query is specific enough
    |
    |--> (ambiguous) --> [Human Interrupt] --> ask for clarification --> loop back
    |
    |--> (clear) --> [Research Agent] -- searches web via Tavily, scores confidence
                          |
                          |--> (confidence >= 6) --> [Synthesis Agent] --> streamed response
                          |
                          |--> (confidence < 6) --> [Validator Agent]
                                                        |
                                                        |--> (sufficient) --> [Synthesis Agent]
                                                        |--> (insufficient, attempts < 3) --> [Research Agent]
                                                        |--> (max attempts reached) --> [Synthesis Agent]
```

## Tech Stack

| Layer     | Technology                                        |
|-----------|---------------------------------------------------|
| Backend   | Python, FastAPI, LangGraph, Anthropic SDK         |
| LLM       | Claude (claude-sonnet-4-6)                        |
| Search    | Tavily API                                        |
| Streaming | Server-Sent Events (SSE)                          |
| Frontend  | React 19, Vite, react-markdown                    |
| State     | LangGraph MemorySaver checkpointer                |

## Project Structure

```
multi-agent-research-assistant/
  backend/
    agents/
      clarity.py        - Evaluates query specificity
      research.py       - Tavily search and Claude analysis
      validator.py      - Research quality assessment
      synthesis.py      - Final response generation with streaming
    graph/
      state.py          - LangGraph state schema (TypedDict)
      nodes.py          - Graph node functions wrapping each agent
      builder.py        - Graph assembly, routing, and interrupt config
    tools/
      search.py         - Tavily search tool wrapper
    config.py           - Environment configuration
    conversation.py     - Conversation manager with thread checkpointing
    main.py             - FastAPI server with SSE streaming endpoint
  frontend/
    src/
      components/
        ChatInterface.jsx       - Main chat UI
        MessageBubble.jsx       - Message rendering with copy button
        AgentStatusTracker.jsx  - Agent pipeline visualization
      hooks/
        useChat.js              - SSE streaming and state management
      styles/
        App.css
      App.jsx
      main.jsx
  run_server.py
```

## Getting Started

### Prerequisites

- Python 3.11 or higher
- Node.js 18 or higher
- [Anthropic API key](https://console.anthropic.com)
- [Tavily API key](https://tavily.com) (free tier works)

### Installation

**1. Clone the repo**
```bash
git clone https://github.com/AhmedIrfan7/multi-agent-research-assistant.git
cd multi-agent-research-assistant
```

**2. Set up environment variables**
```bash
cp .env.example .env
```
Open `.env` and fill in your keys:
```
ANTHROPIC_API_KEY=your_key_here
TAVILY_API_KEY=your_key_here
MODEL_NAME=claude-sonnet-4-6
```

**3. Install backend dependencies**
```bash
pip install -r backend/requirements.txt
```

**4. Install frontend dependencies**
```bash
cd frontend && npm install && cd ..
```

### Running

**Start the backend** (from the project root):
```bash
python run_server.py
```

**Start the frontend** (in a separate terminal):
```bash
cd frontend && npm run dev
```

Open [http://localhost:5173](http://localhost:5173) in your browser.

## How It Works

1. Type any business or company research question and press Enter
2. The **Clarity Agent** checks if the question is specific enough. If ambiguous, it pauses and asks for clarification before continuing
3. The **Research Agent** searches the web via Tavily and assigns a confidence score from 0 to 10
4. If the score is below 6, the **Validator Agent** assesses the findings. If insufficient, it suggests a refined query and loops back to Research (up to 3 attempts)
5. The **Synthesis Agent** generates a structured markdown response that streams live to the screen
6. Follow-up questions like "What about their competitors?" work naturally since conversation history is preserved throughout the session
