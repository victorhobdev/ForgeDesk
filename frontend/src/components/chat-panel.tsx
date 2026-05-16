import React, { useEffect, useState } from 'react';

import type { Chat, ChatRunMode, CreateAskInput, CreateChatInput, CreateMessageInput, Message } from '@/lib/types';

export interface ChatPanelProps {
  projectId: string | null;
  projectName?: string | null;
  chats: Chat[];
  selectedChatId: string | null;
  selectedChatTitle?: string | null;
  messages: Message[];
  isLoadingChats: boolean;
  isLoadingMessages: boolean;
  error: string | null;
  onSelectChat: (chatId: string) => void;
  onCreateChat: (projectId: string, input: CreateChatInput) => Promise<void>;
  onCreateMessage: (chatId: string, input: CreateMessageInput) => Promise<void>;
  onAsk?: (chatId: string, input: CreateAskInput) => Promise<unknown>;
  showChatManagement?: boolean;
  showConversation?: boolean;
}

/* ---- Sidebar chat list ---- */
function ChatSidebar({
  projectId,
  chats,
  selectedChatId,
  isLoadingChats,
  onSelectChat,
  onCreateChat,
}: {
  projectId: string | null;
  chats: Chat[];
  selectedChatId: string | null;
  isLoadingChats: boolean;
  onSelectChat: (id: string) => void;
  onCreateChat: (projectId: string, input: CreateChatInput) => Promise<void>;
}) {
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [creating, setCreating] = useState(false);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!projectId) return;
    setCreating(true);
    try {
      await onCreateChat(projectId, { title });
      setTitle('');
      setShowForm(false);
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="panel" aria-labelledby="chat-sidebar-heading">
      <div className="panel__header">
        <h2 id="chat-sidebar-heading" className="panel__title">Chats</h2>
        <button
          type="button"
          className="panel__add-btn"
          onClick={() => setShowForm(!showForm)}
          aria-label="Add chat"
          disabled={!projectId}
        >
          {showForm ? '−' : '+'}
        </button>
      </div>

      {showForm ? (
        <form onSubmit={handleCreate} className="inline-form">
          <input
            className="inline-form__input"
            aria-label="Chat title"
            placeholder="Chat title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
            disabled={!projectId || creating}
          />
          <button type="submit" className="git__btn git__btn--primary" disabled={!projectId || creating}>
            {creating ? 'Creating…' : 'Create chat'}
          </button>
        </form>
      ) : null}

      {isLoadingChats ? <p className="loading-text">Loading…</p> : null}

      <ul className="item-list">
        {chats.map((chat) => (
          <li key={chat.id}>
            <button
              type="button"
              onClick={() => onSelectChat(chat.id)}
              aria-pressed={selectedChatId === chat.id}
              className={`item-btn${selectedChatId === chat.id ? ' item-btn--selected' : ''}`}
            >
              <span className="item-btn__icon">💬</span>
              <span className="item-btn__text">{chat.title}</span>
            </button>
          </li>
        ))}
      </ul>

      {!isLoadingChats && chats.length === 0 ? (
        <p className="loading-text">No chats yet.</p>
      ) : null}
    </div>
  );
}

/* ---- Role helpers ---- */
function roleLabel(role: string): string {
  switch (role) {
    case 'user': return 'Operator';
    case 'assistant': return 'ForgeDesk AI';
    case 'system': return 'System';
    case 'execution_event': return 'Execution';
    case 'error': return 'Error';
    default: return role;
  }
}

function roleAvatar(role: string): { className: string; label: string } {
  switch (role) {
    case 'user': return { className: 'msg__avatar msg__avatar--user', label: '👤' };
    case 'assistant': return { className: 'msg__avatar msg__avatar--assistant', label: '🤖' };
    default: return { className: 'msg__avatar msg__avatar--system', label: '⚙' };
  }
}

/* ---- Conversation + Composer ---- */
function ConversationComposer({
  projectId,
  selectedChatId,
  messages,
  isLoadingMessages,
  error,
  onCreateMessage,
  onAsk,
}: {
  projectId: string | null;
  selectedChatId: string | null;
  messages: Message[];
  isLoadingMessages: boolean;
  error: string | null;
  onCreateMessage: (chatId: string, input: CreateMessageInput) => Promise<void>;
  onAsk?: (chatId: string, input: CreateAskInput) => Promise<unknown>;
}) {
  const [content, setContent] = useState('');
  const [model, setModel] = useState('');
  const [askContextPaths, setAskContextPaths] = useState<string[]>([]);
  const [askContextDraft, setAskContextDraft] = useState('');
  const [mode, setMode] = useState<ChatRunMode>('ask');
  const [sending, setSending] = useState(false);

  useEffect(() => {
    setMode('ask');
    setContent('');
    setModel('');
    setAskContextPaths([]);
    setAskContextDraft('');
  }, [selectedChatId]);

  function addAskContextPath(rawValue: string) {
    const nextPaths = rawValue
      .split(/[\n,]+/)
      .map((p) => p.trim())
      .filter(Boolean);
    if (nextPaths.length === 0) return;

    setAskContextPaths((current) => {
      const currentSet = new Set(current);
      return [...current, ...nextPaths.filter((path) => !currentSet.has(path))];
    });
    setAskContextDraft('');
  }

  function removeAskContextPath(pathToRemove: string) {
    setAskContextPaths((current) => current.filter((path) => path !== pathToRemove));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedChatId) return;
    setSending(true);
    try {
      if (mode === 'ask') {
        if (!projectId || !onAsk) return;
        const filePaths = askContextDraft.trim()
          ? [...askContextPaths, ...askContextDraft.split(/[\n,]+/).map((p) => p.trim()).filter(Boolean)]
          : askContextPaths;
        await onAsk(selectedChatId, {
          project_id: projectId,
          prompt: content,
          ...(filePaths.length ? { file_paths: filePaths } : {}),
        });
      } else {
        await onCreateMessage(selectedChatId, {
          role: 'user',
          content,
          create_execution: true,
          execution: { mode: 'safe_run', model: model || null },
        });
      }
      setContent('');
      setModel('');
      setAskContextPaths([]);
      setAskContextDraft('');
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      {/* Conversation */}
      <div className="conversation">
        {isLoadingMessages ? <p className="loading-text">Loading messages…</p> : null}
        {error ? <p className="error-text">{error}</p> : null}

        {!isLoadingMessages && selectedChatId && messages.length === 0 ? (
          <p className="msg__empty">No messages yet. Compose the first request below.</p>
        ) : null}

        {!selectedChatId ? (
          <p className="msg__empty">Select a project and chat to begin.</p>
        ) : null}

        {messages.map((msg) => {
          const av = roleAvatar(msg.role);
          return (
            <div key={msg.id} className="msg">
              <div className={av.className}>{av.label}</div>
              <div className="msg__body">
                <div className="msg__role">{roleLabel(msg.role)}</div>
                <div className="msg__content">{msg.content}</div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Composer */}
      <form className="composer" onSubmit={handleSubmit}>
        <div className="composer__title">Compose next action</div>

        <div className="mode-toggle" role="radiogroup">
          <button
            type="button"
            role="radio"
            aria-checked={mode === 'ask'}
            aria-label="Ask / Read-only"
            className={`mode-toggle__btn${mode === 'ask' ? ' mode-toggle__btn--active' : ''}`}
            onClick={() => setMode('ask')}
            disabled={!selectedChatId || sending}
          >
            Ask
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={mode === 'build'}
            aria-label="Build"
            className={`mode-toggle__btn${mode === 'build' ? ' mode-toggle__btn--active' : ''}`}
            onClick={() => setMode('build')}
            disabled={!selectedChatId || sending}
          >
            Build
          </button>
        </div>

        <textarea
          className="composer__textarea"
          aria-label="Message"
          placeholder="Describe the fix or prompt the model…"
          value={content}
          onChange={(e) => setContent(e.target.value)}
          required
          disabled={!selectedChatId || sending}
        />

        <div className="composer__meta">
          {mode === 'ask' ? (
            <div className="context-chips">
              <span className="context-chip-label">Context:</span>
              {askContextPaths.map((chip) => (
                <span key={chip} className="context-chip">
                  <span className="context-chip__icon">{chip.endsWith('.md') ? '📄' : '◇'}</span>
                  {chip}
                  <button
                    type="button"
                    className="context-chip__remove"
                    aria-label={`Remove context file ${chip}`}
                    onClick={() => removeAskContextPath(chip)}
                    disabled={!selectedChatId || sending}
                  >
                    ×
                  </button>
                </span>
              ))}
              <input
                className="composer__model-input"
                aria-label="Context files"
                style={{ maxWidth: 120 }}
                placeholder="+ file path"
                value={askContextDraft}
                onChange={(e) => {
                  setAskContextDraft(e.target.value);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ',') {
                    e.preventDefault();
                    const val = (e.target as HTMLInputElement).value.trim();
                    addAskContextPath(val);
                  }
                }}
                onBlur={(e) => addAskContextPath(e.target.value)}
                disabled={!selectedChatId || sending}
              />
            </div>
          ) : (
            <div className="context-chips">
              <span className="context-chip-label">Model:</span>
              <input
                className="composer__model-input"
                aria-label="Build model (optional)"
                placeholder="e.g. omniroute/cx/gpt-5.4"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                disabled={!selectedChatId || sending}
              />
            </div>
          )}

          <button
            type="submit"
            className={`composer__submit ${mode === 'ask' ? 'composer__submit--ask' : 'composer__submit--build'}`}
            disabled={!selectedChatId || sending || (mode === 'ask' && !projectId)}
          >
            {sending ? 'Sending…' : mode === 'ask' ? 'Ask' : 'Start Build'}
          </button>
        </div>
      </form>
    </>
  );
}

/* ---- Main export ---- */
export function ChatPanel({
  projectId,
  projectName,
  chats,
  selectedChatId,
  selectedChatTitle,
  messages,
  isLoadingChats,
  isLoadingMessages,
  error,
  onSelectChat,
  onCreateChat,
  onCreateMessage,
  onAsk,
  showChatManagement = true,
  showConversation = true,
}: ChatPanelProps) {
  if (showChatManagement && !showConversation) {
    return (
      <ChatSidebar
        projectId={projectId}
        chats={chats}
        selectedChatId={selectedChatId}
        isLoadingChats={isLoadingChats}
        onSelectChat={onSelectChat}
        onCreateChat={onCreateChat}
      />
    );
  }

  if (showConversation && !showChatManagement) {
    return (
      <ConversationComposer
        projectId={projectId}
        selectedChatId={selectedChatId}
        messages={messages}
        isLoadingMessages={isLoadingMessages}
        error={error}
        onCreateMessage={onCreateMessage}
        onAsk={onAsk}
      />
    );
  }

  // Both modes
  return (
    <>
      <ChatSidebar
        projectId={projectId}
        chats={chats}
        selectedChatId={selectedChatId}
        isLoadingChats={isLoadingChats}
        onSelectChat={onSelectChat}
        onCreateChat={onCreateChat}
      />
      <ConversationComposer
        projectId={projectId}
        selectedChatId={selectedChatId}
        messages={messages}
        isLoadingMessages={isLoadingMessages}
        error={error}
        onCreateMessage={onCreateMessage}
        onAsk={onAsk}
      />
    </>
  );
}
