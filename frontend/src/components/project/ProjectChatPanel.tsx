import { useEffect, useRef } from "react";
import { PanelRightClose, Sparkles } from "lucide-react";
import { ChatContainer } from "../chat/ChatContainer";
import { useChat } from "../../hooks/useChat";
import { useChatContext } from "../../hooks/useChatContext";
import { useI18n } from "../../i18n";

interface ProjectChatPanelProps {
  projectId: number;
  projectName: string;
  initialPrompt?: string;
  onPromptConsumed?: () => void;
  onCollapse?: () => void;
  focusSignal?: number;
}

export function ProjectChatPanel({
  projectId,
  projectName,
  initialPrompt,
  onPromptConsumed,
  onCollapse,
  focusSignal,
}: ProjectChatPanelProps) {
  const chat = useChat(projectId);
  const { data: chatContext } = useChatContext(projectId);
  const { t } = useI18n();
  const consumedPromptRef = useRef<string | null>(null);
  const {
    messages,
    isStreaming,
    currentAgent,
    projectId: activeProjectId,
    sendMessage,
    selectProject,
    sessionReady,
  } = chat;

  useEffect(() => {
    if (!sessionReady || activeProjectId === projectId) return;
    void selectProject(projectId);
  }, [activeProjectId, projectId, selectProject, sessionReady]);

  useEffect(() => {
    const prompt = initialPrompt?.trim() ?? "";
    if (!prompt) {
      consumedPromptRef.current = null;
      return;
    }
    if (!sessionReady || isStreaming || activeProjectId !== projectId) return;
    if (consumedPromptRef.current === prompt) return;

    consumedPromptRef.current = prompt;
    void sendMessage(prompt);
    onPromptConsumed?.();
  }, [activeProjectId, initialPrompt, isStreaming, onPromptConsumed, projectId, sendMessage, sessionReady]);

  return (
    <section
      aria-label={t("chat.title")}
      className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-xs"
    >
      <header className="flex shrink-0 items-center justify-between gap-2 border-b border-slate-100 px-3.5 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <Sparkles size={13} />
          </span>
          <div className="min-w-0">
            <h2 className="truncate text-xs font-semibold text-slate-950">
              {t("chat.title")}
              <span className="ml-1.5 font-normal text-slate-400">· {projectName}</span>
            </h2>
          </div>
        </div>

        {onCollapse && (
          <button
            type="button"
            title={t("overview.collapseAiPanel")}
            aria-label={t("overview.collapseAiPanel")}
            onClick={onCollapse}
            className="hidden h-7 w-7 shrink-0 items-center justify-center rounded-lg text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 xl:inline-flex"
          >
            <PanelRightClose size={15} />
          </button>
        )}
      </header>

      <div className="flex min-h-0 flex-1 flex-col overflow-hidden p-3">
        {!sessionReady ? (
          <div className="flex min-h-0 flex-1 items-center justify-center text-sm text-slate-400">
            {t("chat.thinking")}
          </div>
        ) : (
          <ChatContainer
            messages={messages}
            isStreaming={isStreaming}
            currentAgent={currentAgent}
            sendMessage={sendMessage}
            hasMessages={messages.length > 0}
            projectId={activeProjectId}
            projectContext={chatContext ?? null}
            compact
            focusSignal={focusSignal}
          />
        )}
      </div>
    </section>
  );
}
