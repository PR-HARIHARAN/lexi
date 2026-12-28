import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { SendHorizonal, Loader2, Sparkles, Bot, User, Globe, Search, MessageSquarePlus, ChevronDown, Scale, Landmark, ShieldCheck } from "lucide-react";

type ToolCall = {
  id: string;
  name: string;
  input: any;
  output?: any;
  status: "running" | "completed";
};

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  isStreaming?: boolean;
  toolCalls?: ToolCall[];
};

export function Chat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      content: "Hello! I'm Lexi. How can I help you with Indian Law today?",
    },
  ]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollTop = scrollContainerRef.current.scrollHeight;
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const submitQuery = async (query: string) => {
    if (!query.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: query,
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    const botMessageId = (Date.now() + 1).toString();
    
    setMessages((prev) => [
      ...prev,
      { id: botMessageId, role: "assistant", content: "", isStreaming: true },
    ]);

    try {
      const response = await fetch("http://localhost:8000/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ query: userMessage.content }),
      });

      if (!response.ok) {
        throw new Error("Failed to connect to the server.");
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder("utf-8");
      
      if (!reader) throw new Error("No response body.");

      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        
        const events = buffer.split("\n\n");
        buffer = events.pop() || ""; 

        for (const event of events) {
          if (event.startsWith("event: ")) {
            const lines = event.split("\n");
            const firstLine = lines[0] ?? "";
            const eventType = firstLine.replace("event: ", "");
            const dataLine = lines.find((l) => l.startsWith("data: "));
            
            if (dataLine) {
              const dataStr = dataLine.replace("data: ", "");
              try {
                const data = JSON.parse(dataStr);
                
                if (eventType === "token") {
                  setMessages((prev) => 
                    prev.map((msg) => 
                      msg.id === botMessageId 
                        ? { ...msg, content: msg.content + data.content } 
                        : msg
                    )
                  );
                } else if (eventType === "tool_start") {
                  const newToolCall: ToolCall = { 
                    id: Date.now().toString() + Math.random().toString(), 
                    name: data.name, 
                    input: data.input, 
                    status: "running" 
                  };
                  setMessages((prev) => 
                    prev.map((msg) => {
                      if (msg.id === botMessageId) {
                        return { ...msg, toolCalls: [...(msg.toolCalls || []), newToolCall] };
                      }
                      return msg;
                    })
                  );
                } else if (eventType === "tool_end") {
                  setMessages((prev) => 
                    prev.map((msg) => {
                      if (msg.id === botMessageId) {
                        const toolCalls = msg.toolCalls || [];
                        const updatedToolCalls = [...toolCalls];
                        for (let i = updatedToolCalls.length - 1; i >= 0; i--) {
                          const current = updatedToolCalls[i];
                          if (current && current.name === data.name && current.status === "running") {
                            updatedToolCalls[i] = {
                              ...current,
                              output: data.output,
                              status: "completed",
                            };
                            break;
                          }
                        }
                        return { ...msg, toolCalls: updatedToolCalls };
                      }
                      return msg;
                    })
                  );
                } else if (eventType === "error") {
                  console.error("Error from server:", data.message);
                } else if (eventType === "status" && data.message === "completed") {
                  setMessages((prev) => 
                    prev.map((msg) => 
                      msg.id === botMessageId 
                        ? { ...msg, isStreaming: false } 
                        : msg
                    )
                  );
                }
              } catch (err) {
                console.error("Failed to parse event data", err);
              }
            }
          }
        }
      }
    } catch (error) {
      console.error(error);
      setMessages((prev) => [
        ...prev,
        { id: Date.now().toString(), role: "assistant", content: "Sorry, I encountered an error. Please ensure the backend is running." }
      ]);
    } finally {
      setIsLoading(false);
      setMessages((prev) => 
        prev.map((msg) => 
          msg.id === botMessageId 
            ? { ...msg, isStreaming: false } 
            : msg
        )
      );
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitQuery(input);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitQuery(input);
    }
  };

  const TOOL_UI_META: Record<string, { runningLabel: string; summaryLabel: string; icon: React.ReactNode }> = {
    lookup_indian_statute: {
      runningLabel: "Checking Indian Acts & sections...",
      summaryLabel: "Statute Sources",
      icon: <Scale size={14} />,
    },
    get_rbi_notifications: {
      runningLabel: "Fetching RBI notifications & circulars...",
      summaryLabel: "RBI Circulars & Notifications",
      icon: <Landmark size={14} />,
    },
    get_sebi_circulars: {
      runningLabel: "Fetching SEBI circulars & orders...",
      summaryLabel: "SEBI Circulars & Orders",
      icon: <ShieldCheck size={14} />,
    },
  };

  const renderToolCall = (tool: ToolCall, index: number) => {
    const meta = TOOL_UI_META[tool.name] || {
      runningLabel: "Searching the web...",
      summaryLabel: "Web Search Sources",
      icon: <Globe size={14} />,
    };

    if (tool.status === "running") {
      return (
        <div key={tool.id} className="flex items-center gap-2 text-xs font-medium text-[var(--text-secondary)] bg-black/5 dark:bg-white/5 p-2 rounded-lg mb-3 border border-[var(--border-color)] w-fit animate-fade-in-up">
          <Search size={14} className="animate-pulse" />
          <span className="animate-pulse">{meta.runningLabel}</span>
        </div>
      );
    }

    if (tool.output) {
      let items: { title: string; url: string; domain: string; isOfficial?: boolean }[] = [];
      let usedFallback = false;
      let isOfficialEnvelope: boolean | undefined = undefined;

      try {
        const parsed = typeof tool.output === "string" ? JSON.parse(tool.output) : tool.output;

        if (parsed && typeof parsed === "object" && Array.isArray(parsed.results)) {
          usedFallback = Boolean(parsed.used_fallback);
          isOfficialEnvelope = typeof parsed.is_official_source === "boolean" ? parsed.is_official_source : undefined;
          items = parsed.results
            .filter((res: any) => res && res.url)
            .map((res: any) => {
              let fallbackDomain = res.domain || "";
              if (!fallbackDomain) {
                try {
                  fallbackDomain = new URL(res.url).hostname.replace("www.", "");
                } catch {
                  fallbackDomain = res.url;
                }
              }
              return {
                title: res.title || fallbackDomain,
                url: res.url,
                domain: fallbackDomain,
                isOfficial: Boolean(res.is_official_source),
              };
            });
        } else if (Array.isArray(parsed)) {
          items = parsed
            .filter((res: any) => res && res.url)
            .map((res: any) => {
              let domain = "";
              try {
                domain = new URL(res.url).hostname.replace("www.", "");
              } catch {
                domain = res.url;
              }
              return { title: res.title || domain, url: res.url, domain, isOfficial: false };
            });
        }
      } catch {
        // Ignored
      }

      // Deduplicate by URL
      const seen = new Set<string>();
      items = items.filter((item) => {
        if (seen.has(item.url)) return false;
        seen.add(item.url);
        return true;
      });

      if (items.length > 0) {
        return (
          <details key={tool.id} className="mt-4 pt-3 border-t border-[var(--border-color)] animate-fade-in-up group" style={{ animationDelay: "0.1s" }}>
            <summary className="text-xs font-semibold mb-2 flex items-center gap-1.5 text-[var(--text-secondary)] cursor-pointer select-none outline-none list-none group-open:mb-3">
              {meta.icon}
              <span>{meta.summaryLabel}</span>
              {isOfficialEnvelope === true && !usedFallback && (
                <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                  Official
                </span>
              )}
              {usedFallback && (
                <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20">
                  Fallback used
                </span>
              )}
              <ChevronDown size={14} className="transition-transform group-open:rotate-180 ml-auto" />
            </summary>
            <div className="flex flex-col gap-2">
              {items.map((item, idx) => (
                <a
                  key={idx}
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex flex-col gap-0.5 text-xs bg-black/5 dark:bg-white/5 hover:bg-black/10 dark:hover:bg-white/10 p-2.5 rounded-lg border border-[var(--border-color)] transition-colors w-full max-w-sm"
                  title={item.url}
                >
                  <div className="flex items-center gap-1.5">
                    <span className="font-semibold text-[var(--text-primary)] truncate">{item.title}</span>
                    {item.isOfficial && (
                      <span className="text-[9px] flex-shrink-0 px-1 py-0.2 rounded bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                        .gov/.org
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] text-[var(--text-secondary)] truncate">{item.domain}</span>
                </a>
              ))}
            </div>
          </details>
        );
      }

      if (isOfficialEnvelope !== undefined || usedFallback) {
        return (
          <div key={tool.id} className="mt-4 pt-3 border-t border-[var(--border-color)] flex items-center gap-1.5 text-xs text-[var(--text-secondary)] animate-fade-in-up">
            {meta.icon}
            <span>{meta.summaryLabel}</span>
            {isOfficialEnvelope === true && !usedFallback && (
              <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                Official
              </span>
            )}
            {usedFallback && (
              <span className="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20">
                Fallback used
              </span>
            )}
            <span className="text-[10px] opacity-70 ml-1">No matching items</span>
          </div>
        );
      }
    }
    return null;
  };

  const parseMessageContent = (content: string, isStreaming = false) => {
    let mainContent = content;
    let followUps: string[] = [];
    let parsedSources: {name: string, url: string}[] = [];

    const cleanedContent = content.replace(/^```(?:json)?\n?/i, '').replace(/\n?```$/i, '').trim();
    if (!cleanedContent) return { mainContent: "", followUps, parsedSources };

    try {
      const parsed = JSON.parse(cleanedContent);
      mainContent = parsed.answer || "";
      
      const rawSources = parsed.sources || [];
      const linkRegex = /\[([^\]]+)\]\((https?:\/\/[^\)]+)\)/;
      parsedSources = rawSources.map((s: string) => {
        const match = s.match(linkRegex);
        if (match) return { name: match[1], url: match[2] };
        return { name: s, url: s }; 
      });

      followUps = parsed.follow_up_questions || [];
    } catch (e) {
      // If JSON is incomplete (streaming), extract just the answer field with regex
      const answerMatch = content.match(/"answer"\s*:\s*"([\s\S]*?)(?:"\s*,|"\s*\}|$)/);
      if (answerMatch && answerMatch[1] !== undefined) {
        // Unescape quotes and newlines
        mainContent = answerMatch[1].replace(/\\"/g, '"').replace(/\\n/g, '\n');
      } else if (!isStreaming) {
        // Model returned plain Markdown or malformed JSON — show it instead of hiding the reply
        const followUpRegex = /\n*(?:#{1,4}\s*|\*{0,2})(?:Suggested\s+)?Follow[- ]?[Uu]p\s+Questions?\s*:?\*{0,2}\s*\n+([\s\S]*)$/;
        const match = content.match(followUpRegex);
        if (match && match[1]) {
          const items = match[1]
            .split("\n")
            .map((line) => line.replace(/^\s*(?:\d+[\.\)]|[-*•])\s*/, "").trim())
            .filter((line) => line.length > 0 && line.endsWith("?"));
          if (items.length > 0) {
            followUps = items.slice(0, 5);
            mainContent = content.slice(0, match.index).trim();
          } else {
            mainContent = content;
          }
        } else {
          mainContent = content;
        }
      } else if (!cleanedContent.startsWith("{") && !content.trimStart().startsWith("```")) {
        // Plain Markdown is streaming (not JSON)
        mainContent = content;
      } else {
        // Before "answer" starts streaming in JSON, show loading dots
        mainContent = "";
      }
    }

    return { mainContent, followUps, parsedSources };
  };

  return (
    <div className="flex flex-col h-screen max-w-5xl mx-auto w-full p-4 md:p-8 relative z-10 transition-all duration-300">
      <header className="flex items-center gap-3 mb-8 animate-fade-in-up glass-panel p-4 rounded-2xl" style={{ animationDelay: '0.1s' }}>
        <div className="w-10 h-10 rounded-xl bg-[var(--text-primary)] flex items-center justify-center text-[var(--bg-primary)] shadow-lg">
          <Sparkles size={20} />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Lexi Chat</h1>
          <p className="text-sm text-[var(--text-secondary)]">Your intelligent legal assistant</p>
        </div>
      </header>

      <div ref={scrollContainerRef} className="flex-1 overflow-y-auto mb-6 pr-2 flex flex-col gap-6 scroll-smooth">
        {messages.map((message, index) => {
          const { mainContent, followUps, parsedSources } =
            message.role === "assistant"
              ? parseMessageContent(message.content, Boolean(message.isStreaming))
              : { mainContent: message.content, followUps: [], parsedSources: [] };

          return (
            <div
              key={message.id}
              className={`flex gap-4 animate-fade-in-up max-w-[85%] ${
                message.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"
              }`}
              style={{ animationDelay: `${Math.min(index * 0.05, 0.3)}s` }}
            >
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center mt-1 border ${
                message.role === "user" 
                  ? "bg-[var(--text-primary)] text-[var(--bg-primary)] border-[var(--text-primary)]" 
                  : "glass-panel text-[var(--text-primary)]"
              }`}>
                {message.role === "user" ? <User size={16} /> : <Bot size={16} />}
              </div>
              
              <div className={`flex flex-col gap-3 w-full ${message.role === "user" ? "items-end" : "items-start"}`}>
                <div className={`p-4 rounded-2xl glass-panel w-full ${
                  message.role === "user" 
                    ? "bg-[var(--user-msg-bg)] rounded-tr-sm" 
                    : "bg-[var(--bot-msg-bg)] rounded-tl-sm"
                }`}>
                  {message.role === "assistant" ? (
                    <div className="flex flex-col">
                      {message.toolCalls?.map((tool, idx) => 
                        tool.status === "running" ? renderToolCall(tool, idx) : null
                      )}
                      
                      <div className="markdown-body">
                        {mainContent === "" && message.isStreaming && (!message.toolCalls || message.toolCalls.every(t => t.status === "completed")) ? (
                          <div className="flex items-center gap-1.5 h-6">
                            <div className="w-2 h-2 rounded-full bg-[var(--text-secondary)] animate-pulse-slow"></div>
                            <div className="w-2 h-2 rounded-full bg-[var(--text-secondary)] animate-pulse-slow" style={{ animationDelay: '0.2s' }}></div>
                            <div className="w-2 h-2 rounded-full bg-[var(--text-secondary)] animate-pulse-slow" style={{ animationDelay: '0.4s' }}></div>
                          </div>
                        ) : (
                          <ReactMarkdown 
                            remarkPlugins={[remarkGfm]}
                            components={{
                              a: ({ node, ...props }) => (
                                <a 
                                  {...props} 
                                  className="inline-flex items-center gap-1 text-[11px] font-medium bg-black/5 dark:bg-white/5 hover:bg-black/10 dark:hover:bg-white/10 px-2 py-0.5 rounded-full border border-[var(--border-color)] transition-colors mx-0.5 no-underline align-middle shadow-sm" 
                                  target="_blank" 
                                  rel="noopener noreferrer"
                                >
                                  <Globe size={10} />
                                  <span className="truncate max-w-[150px]">{props.children}</span>
                                </a>
                              )
                            }}
                          >
                            {mainContent}
                          </ReactMarkdown>
                        )}
                        {message.isStreaming && mainContent !== "" && (
                          <span className="inline-block w-1.5 h-4 ml-1 align-middle bg-[var(--text-primary)] animate-pulse"></span>
                        )}
                      </div>

                      {/* Display Markdown Extracted Sources */}
                      {parsedSources.length > 0 && !message.isStreaming && (
                        <details className="mt-4 pt-3 border-t border-[var(--border-color)] group animate-fade-in-up" style={{ animationDelay: '0.1s' }}>
                          <summary className="text-xs font-semibold flex items-center gap-1.5 text-[var(--text-secondary)] cursor-pointer select-none outline-none list-none group-open:mb-3">
                            <Globe size={14} /> Knowledge Sources 
                            <ChevronDown size={14} className="transition-transform group-open:rotate-180 ml-auto" />
                          </summary>
                          <div className="flex flex-col gap-2">
                            {parsedSources.map((src, idx) => (
                              <a 
                                key={idx} 
                                href={src.url} 
                                target="_blank" 
                                rel="noopener noreferrer" 
                                className="flex flex-col gap-0.5 text-xs bg-black/5 dark:bg-white/5 hover:bg-black/10 dark:hover:bg-white/10 p-2.5 rounded-lg border border-[var(--border-color)] transition-colors w-full max-w-sm"
                              >
                                <span className="font-semibold text-[var(--text-primary)] truncate">{src.name}</span>
                                <span className="text-[10px] text-[var(--text-secondary)] truncate">{src.url}</span>
                              </a>
                            ))}
                          </div>
                        </details>
                      )}

                      {/* Tool (Web Search) Sources */}
                      {message.toolCalls?.map((tool, idx) => 
                        tool.status === "completed" ? renderToolCall(tool, idx) : null
                      )}
                    </div>
                  ) : (
                    <div className="whitespace-pre-wrap">{mainContent}</div>
                  )}
                </div>

                {/* Render followups directly below the chat bubble container */}
                {followUps.length > 0 && !message.isStreaming && (
                  <div className="flex flex-col gap-2 mt-1 animate-fade-in-up w-full" style={{ animationDelay: '0.2s' }}>
                    <span className="text-xs font-semibold text-[var(--text-secondary)] ml-1 flex items-center gap-1.5">
                      <MessageSquarePlus size={14} /> Suggested Follow-ups
                    </span>
                    <div className="flex flex-col gap-2 w-full max-w-sm">
                      {followUps.map((question, qIdx) => (
                        <button
                          key={qIdx}
                          type="button"
                          onClick={() => submitQuery(question)}
                          disabled={isLoading}
                          className="cursor-pointer text-left text-[13px] bg-[var(--glass-bg)] hover:bg-[var(--text-primary)] hover:text-[var(--bg-primary)] text-[var(--text-primary)] px-3.5 py-2.5 rounded-xl border border-[var(--border-color)] hover:border-[var(--text-primary)] transition-all duration-200 shadow-sm active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed w-full"
                        >
                          {question}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}
        <div className="h-4" /> {/* Padding bottom element for scroll */}
      </div>

      <div className="relative mt-auto animate-fade-in-up" style={{ animationDelay: '0.4s' }}>
        <form 
          onSubmit={handleSubmit}
          className="relative flex items-end gap-2 glass-panel p-2 rounded-2xl transition-all duration-300 hover:shadow-lg focus-within:shadow-xl focus-within:border-[var(--text-secondary)]"
        >
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message Lexi..."
            className="flex-1 max-h-32 min-h-[44px] bg-transparent resize-none outline-none py-2.5 px-3 text-[var(--text-primary)] placeholder:text-[var(--text-secondary)]"
            rows={1}
            disabled={isLoading}
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className="flex-shrink-0 w-11 h-11 mb-0.5 mr-0.5 rounded-xl bg-[var(--text-primary)] text-[var(--bg-primary)] flex items-center justify-center transition-transform hover:scale-105 active:scale-95 disabled:opacity-50 disabled:hover:scale-100 disabled:cursor-not-allowed"
          >
            {isLoading && !messages[messages.length - 1]?.toolCalls?.some(t => t.status === "running") ? (
              <Loader2 size={20} className="animate-spin" />
            ) : (
              <SendHorizonal size={20} />
            )}
          </button>
        </form>
        <p className="text-center text-xs text-[var(--text-secondary)] mt-3 glass-panel inline-block px-3 py-1 rounded-full mx-auto shadow-sm">
          Lexi can make mistakes. Consider verifying important information.
        </p>
      </div>
    </div>
  );
}
