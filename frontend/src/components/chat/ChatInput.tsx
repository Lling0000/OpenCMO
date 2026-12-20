import { useEffect, useState, useRef } from "react";
import { Send } from "lucide-react";
import { useI18n } from "../../i18n";

export function ChatInput({
  onSend,
  disabled,
  compact = false,
  focusSignal,
}: {
  onSend: (content: string) => void;
  disabled: boolean;
  compact?: boolean;
  focusSignal?: number;
}) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { t } = useI18n();

  useEffect(() => {
    if (focusSignal && focusSignal > 0) {
      textareaRef.current?.focus();
    }
  }, [focusSignal]);

  const handleSubmit = () => {
    if (!value.trim() || disabled) return;
    onSend(value);
    setValue("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const handleInput = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${textareaRef.current.scrollHeight}px`;
    }
  };

  return (
    <div
      className={`${compact ? "mt-2" : "mt-4"} relative flex items-end rounded-[1.5rem] bg-slate-50 p-1 ring-1 ring-slate-200/70 transition-shadow focus-within:ring-slate-300 focus-within:shadow-sm`}
    >
      <textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        onInput={handleInput}
        disabled={disabled}
        placeholder={t("chat.placeholder")}
        rows={1}
        className={`flex-1 resize-none bg-transparent focus:outline-none disabled:cursor-not-allowed disabled:opacity-50 text-slate-800 placeholder:text-slate-400 ${
          compact ? "max-h-32 px-3.5 py-2.5 text-sm" : "max-h-48 px-4 py-3 text-[15px]"
        }`}
      />
      <button
        type="button"
        onClick={handleSubmit}
        disabled={disabled || !value.trim()}
        className={`mb-1 mr-1 flex shrink-0 items-center justify-center rounded-full bg-slate-900 text-white shadow-sm transition-transform hover:scale-105 active:scale-95 disabled:opacity-40 disabled:hover:scale-100 ${
          compact ? "h-8 w-8" : "h-10 w-10"
        }`}
      >
        <Send size={compact ? 14 : 16} className="-ml-0.5" />
      </button>
    </div>
  );
}
