import React, { useState } from 'react';

import type { Chat, CreateChatInput, CreateMessageInput, Message } from '@/lib/types';

export interface ChatPanelProps {
  projectId: string | null;
  chats: Chat[];
  selectedChatId: string | null;
  messages: Message[];
  isLoadingChats: boolean;
  isLoadingMessages: boolean;
  error: string | null;
  onSelectChat: (chatId: string) => void;
  onCreateChat: (projectId: string, input: CreateChatInput) => Promise<void>;
  onCreateMessage: (chatId: string, input: CreateMessageInput) => Promise<void>;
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
  chats,
  selectedChatId,
  messages,
  isLoadingChats,
  isLoadingMessages,
  error,
  onSelectChat,
  onCreateChat,
  onCreateMessage,
  showChatManagement = true,
  showConversation = true,
}: ChatPanelProps) {
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [model, setModel] = useState('');
  const [createExecution, setCreateExecution] = useState(false);
  const [isCreatingChat, setIsCreatingChat] = useState(false);
  const [isCreatingMessage, setIsCreatingMessage] = useState(false);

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
      await onCreateMessage(selectedChatId, {
        role: 'user',
        content,
        create_execution: createExecution,
        execution: createExecution
          ? {
              mode: 'safe_run',
              model: model || null,
            }
          : null,
      });
      setContent('');
      setModel('');
      setCreateExecution(false);
    } finally {
      setIsCreatingMessage(false);
    }
  }

  return (
    <section style={panelStyle} aria-labelledby="chat-panel-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h2 id="chat-panel-heading" style={{ margin: 0 }}>Chats</h2>
          <p style={{ margin: '0.35rem 0 0', color: '#57606a' }}>
            {showChatManagement && showConversation
              ? 'Create a chat, then post a user message and optionally launch a safe run.'
              : showChatManagement
                ? 'Select or create a chat for the current project before composing the next request.'
                : 'Write a message for the selected chat, then Ask or Build the next workflow step.'}
          </p>
        </div>
        {isLoadingChats ? <span>Loading chats...</span> : null}
      </div>

      {error ? <p role="alert">{error}</p> : null}

      {showChatManagement ? (
        <>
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
            {!isLoadingChats && chats.length === 0 ? <p>No chats yet.</p> : null}
          </div>
        </>
      ) : null}

      {showConversation ? (
        <div style={{ marginTop: showChatManagement ? '1rem' : '1rem' }}>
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

          <form onSubmit={handleCreateMessage}>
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

            <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.75rem' }}>
              <input
                type="checkbox"
                checked={createExecution}
                onChange={(event) => setCreateExecution(event.target.checked)}
                disabled={!selectedChatId || isCreatingMessage}
              />
              <span>Create execution in `safe_run` mode</span>
            </label>

            <label style={{ display: 'grid', gap: '0.25rem', marginBottom: '0.75rem' }}>
              <span>Execution model (optional)</span>
              <input
                style={inputStyle}
                value={model}
                onChange={(event) => setModel(event.target.value)}
                disabled={!selectedChatId || !createExecution || isCreatingMessage}
              />
            </label>

            <button type="submit" disabled={!selectedChatId || isCreatingMessage}>
              {isCreatingMessage ? 'Sending...' : 'Send message'}
            </button>
          </form>
        </div>
      ) : null}
    </section>
  );
}
