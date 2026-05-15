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

const panelStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '12px',
  padding: '1rem',
  backgroundColor: '#ffffff',
};

const inputStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '8px',
  padding: '0.6rem 0.75rem',
  font: 'inherit',
};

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
  const panelHeading = showChatManagement ? 'Chats' : 'Conversation';
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [model, setModel] = useState('');
  const [askContextPaths, setAskContextPaths] = useState('README.md');
  const [mode, setMode] = useState<ChatRunMode>('ask');
  const [isCreatingChat, setIsCreatingChat] = useState(false);
  const [isCreatingMessage, setIsCreatingMessage] = useState(false);

  useEffect(() => {
    setMode('ask');
    setContent('');
    setModel('');
    setAskContextPaths('README.md');
  }, [selectedChatId]);

  async function handleCreateChat(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!projectId) {
      return;
    }

    setIsCreatingChat(true);
    try {
      await onCreateChat(projectId, { title });
      setTitle('');
    } finally {
      setIsCreatingChat(false);
    }
  }

  async function handleCreateMessage(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedChatId) {
      return;
    }

    setIsCreatingMessage(true);
    try {
      if (mode === 'ask') {
        if (!projectId || !onAsk) {
          return;
        }

        const filePaths = askContextPaths
          .split(/[\n,]+/)
          .map((path) => path.trim())
          .filter(Boolean);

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
          execution: {
            mode: 'safe_run',
            model: model || null,
          },
        });
      }

      setContent('');
      setModel('');
      setAskContextPaths('README.md');
    } finally {
      setIsCreatingMessage(false);
    }
  }

  return (
    <section style={panelStyle} aria-labelledby="chat-panel-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h2 id="chat-panel-heading" style={{ margin: 0 }}>{panelHeading}</h2>
          <p style={{ margin: '0.35rem 0 0', color: '#57606a' }}>
            {showChatManagement && showConversation
              ? 'Ask quick read-only questions or start a slower Build execution.'
              : showChatManagement
                ? 'Select or create a chat for the current project before composing the next request.'
                : 'Review the selected chat, then Ask or Build the next workflow step.'}
          </p>
        </div>
        {isLoadingChats ? <span>Loading chats...</span> : null}
      </div>

      {error ? <p role="alert">{error}</p> : null}

      {showChatManagement ? (
        <>
          <div style={{ marginTop: '1rem', padding: '0.75rem', borderRadius: '10px', border: '1px solid #d8dee4', background: '#f6f8fa' }}>
            <strong style={{ display: 'block', marginBottom: '0.25rem' }}>Step 2: choose the active chat</strong>
            <p style={{ margin: 0, color: '#57606a' }}>
              {projectId
                ? `Project context: ${projectName ?? 'selected project'}. Create or select one chat before moving to message composition.`
                : 'Select a project first, then create or choose a chat for this workflow.'}
            </p>
          </div>

          <form onSubmit={handleCreateChat} style={{ marginTop: '1rem' }}>
            <label style={{ display: 'grid', gap: '0.25rem' }}>
              <span>Chat title</span>
              <input
                style={inputStyle}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                required
                disabled={!projectId || isCreatingChat}
              />
            </label>
            <button type="submit" disabled={!projectId || isCreatingChat} style={{ marginTop: '0.75rem' }}>
              {isCreatingChat ? 'Creating...' : 'Create chat'}
            </button>
          </form>

          <div style={{ marginTop: '1rem' }}>
            <h3 style={{ marginTop: 0 }}>Chat list</h3>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: '0.5rem' }}>
              {chats.map((chat) => (
                <li key={chat.id}>
                  <button
                    type="button"
                    onClick={() => onSelectChat(chat.id)}
                    aria-pressed={selectedChatId === chat.id}
                    style={{
                      width: '100%',
                      textAlign: 'left',
                      border: selectedChatId === chat.id ? '2px solid #8250df' : '1px solid #d0d7de',
                      borderRadius: '10px',
                      padding: '0.75rem',
                      background: selectedChatId === chat.id ? '#fbefff' : '#f6f8fa',
                    }}
                  >
                    <strong>{chat.title}</strong>
                  </button>
                </li>
              ))}
            </ul>
            {!isLoadingChats && chats.length === 0 ? <p>No chats yet. Create one to unlock the Ask/Build composer.</p> : null}
          </div>
        </>
      ) : null}

      {showConversation ? (
        <div style={{ marginTop: '1rem' }}>
          <div style={{ marginBottom: '1rem', padding: '0.75rem', borderRadius: '10px', border: '1px solid #d8dee4', background: '#f6f8fa' }}>
            <strong style={{ display: 'block', marginBottom: '0.25rem' }}>Step 3: write the next message</strong>
            <p style={{ margin: '0 0 0.35rem', color: '#57606a' }}>
              Active project: {projectName ?? 'No project selected'}
            </p>
            <p style={{ margin: 0, color: '#57606a' }}>
              Active chat: {selectedChatTitle ?? 'No chat selected'}
            </p>
          </div>

          <h3 style={{ marginTop: 0 }}>Messages</h3>
          {isLoadingMessages ? <p>Loading messages...</p> : null}
          <ul style={{ listStyle: 'none', padding: 0, margin: '0 0 1rem', display: 'grid', gap: '0.5rem' }}>
            {messages.map((message) => (
              <li key={message.id} style={{ border: '1px solid #d0d7de', borderRadius: '10px', padding: '0.75rem' }}>
                <strong>{message.role}</strong>
                <p style={{ marginBottom: 0 }}>{message.content}</p>
              </li>
            ))}
          </ul>

          {!isLoadingMessages && selectedChatId && messages.length === 0 ? (
            <p>No messages yet. Step 3 starts here: write the first Ask or Build request for this chat.</p>
          ) : null}

          {!selectedChatId ? <p>No chat selected. Complete Step 2 before composing a message.</p> : null}

          <form onSubmit={handleCreateMessage}>
            <fieldset style={{ border: '1px solid #d0d7de', borderRadius: '8px', padding: '0.75rem', margin: '0 0 0.75rem' }}>
              <legend>Step 4: Ask or Build</legend>
              <label style={{ display: 'grid', gap: '0.15rem', marginBottom: '0.5rem' }}>
                <span style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input
                    type="radio"
                    aria-label="Ask / Read-only"
                    name="chat-run-mode"
                    value="ask"
                    checked={mode === 'ask'}
                    onChange={() => setMode('ask')}
                    disabled={!selectedChatId || isCreatingMessage}
                  />
                  <strong>Ask / Read-only</strong>
                </span>
                <span style={{ color: '#57606a' }}>Default mode. Read-only guidance only, never mutates files, and never starts a SWE-AF execution.</span>
              </label>
              <label style={{ display: 'grid', gap: '0.15rem' }}>
                <span style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input
                    type="radio"
                    aria-label="Build"
                    name="chat-run-mode"
                    value="build"
                    checked={mode === 'build'}
                    onChange={() => setMode('build')}
                    disabled={!selectedChatId || isCreatingMessage}
                  />
                  <strong>Build</strong>
                </span>
                <span style={{ color: '#57606a' }}>Explicit SWE-AF <code>safe_run</code> workflow that can change files and creates an execution record.</span>
              </label>
            </fieldset>

            <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
              <span>Message</span>
              <textarea
                style={{ ...inputStyle, minHeight: '5rem' }}
                value={content}
                onChange={(event) => setContent(event.target.value)}
                required
                disabled={!selectedChatId || isCreatingMessage}
              />
            </label>

            {mode === 'ask' ? (
              <>
                <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
                  <span>Context files</span>
                  <textarea
                    aria-label="Context files"
                    style={{ ...inputStyle, minHeight: '3.5rem' }}
                    value={askContextPaths}
                    onChange={(event) => setAskContextPaths(event.target.value)}
                    disabled={!selectedChatId || isCreatingMessage}
                  />
                </label>
                <p style={{ margin: '0 0 0.75rem', color: '#57606a' }}>
                  Ask reads only the relative files listed here, separated by line or comma. It never requests a build execution.
                </p>
              </>
            ) : (
              <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
                <span>Build model (optional)</span>
                <input
                  style={inputStyle}
                  value={model}
                  onChange={(event) => setModel(event.target.value)}
                  disabled={!selectedChatId || isCreatingMessage}
                />
              </label>
            )}

            <button type="submit" disabled={!selectedChatId || isCreatingMessage || (mode === 'ask' && !projectId)}>
              {isCreatingMessage ? 'Sending...' : mode === 'ask' ? 'Ask' : 'Start Build'}
            </button>
          </form>
        </div>
      ) : null}
    </section>
  );
}
