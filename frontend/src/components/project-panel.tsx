import React, { useState } from 'react';

import type { CreateProjectInput, Project } from '@/lib/types';

export interface ProjectPanelProps {
  projects: Project[];
  selectedProjectId: string | null;
  isLoading: boolean;
  error: string | null;
  onSelectProject: (projectId: string) => void;
  onCreateProject: (input: CreateProjectInput) => Promise<void>;
}

const panelStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '12px',
  padding: '1rem',
  backgroundColor: '#ffffff',
};

const listStyle = {
  listStyle: 'none',
  padding: 0,
  margin: '0.75rem 0 0',
  display: 'grid',
  gap: '0.5rem',
};

const fieldStyle = {
  display: 'grid',
  gap: '0.25rem',
  marginBottom: '0.75rem',
};

const inputStyle = {
  border: '1px solid #d0d7de',
  borderRadius: '8px',
  padding: '0.6rem 0.75rem',
  font: 'inherit',
};

export function ProjectPanel({
  projects,
  selectedProjectId,
  isLoading,
  error,
  onSelectProject,
  onCreateProject,
}: ProjectPanelProps) {
  const [name, setName] = useState('');
  const [hostPath, setHostPath] = useState('');
  const [containerPath, setContainerPath] = useState('');
  const [description, setDescription] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);

    try {
      await onCreateProject({
        name,
        host_path: hostPath,
        container_path: containerPath,
        description: description || null,
      });
      setName('');
      setHostPath('');
      setContainerPath('');
      setDescription('');
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section style={panelStyle} aria-labelledby="project-panel-heading">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center' }}>
        <div>
          <h2 id="project-panel-heading" style={{ margin: 0 }}>Projects</h2>
          <p style={{ margin: '0.35rem 0 0', color: '#57606a' }}>Register a local repository before creating chats or Git actions.</p>
        </div>
        {isLoading ? <span>Loading projects...</span> : null}
      </div>

      <div
        style={{
          marginTop: '1rem',
          padding: '0.75rem',
          borderRadius: '10px',
          border: '1px solid #d8dee4',
          background: '#f6f8fa',
          color: '#24292f',
        }}
      >
        <strong style={{ display: 'block', marginBottom: '0.35rem' }}>Compose-safe registration</strong>
        <p style={{ margin: '0 0 0.35rem' }}>
          When the backend runs in Docker Compose, register repositories with host-mounted Linux-style paths such as <code>/host-projects/ForgeDesk</code> so the container can reach the repo.
        </p>
        <p style={{ margin: 0, color: '#57606a' }}>
          Avoid direct Windows paths like <code>C:\Users\you\ForgeDesk</code> for Compose-backed runs because the backend container cannot resolve them as mounted workspace paths.
        </p>
      </div>

      {error ? <p role="alert">{error}</p> : null}

      <form onSubmit={handleSubmit} style={{ marginTop: '1rem' }}>
        <label style={fieldStyle}>
          <span>Project name</span>
          <input style={inputStyle} value={name} onChange={(event) => setName(event.target.value)} required />
        </label>

        <label style={fieldStyle}>
          <span>Host path</span>
          <input style={inputStyle} value={hostPath} onChange={(event) => setHostPath(event.target.value)} required />
        </label>

        <label style={fieldStyle}>
          <span>Container path</span>
          <input style={inputStyle} value={containerPath} onChange={(event) => setContainerPath(event.target.value)} required />
        </label>

        <label style={fieldStyle}>
          <span>Description</span>
          <textarea style={{ ...inputStyle, minHeight: '4.5rem' }} value={description} onChange={(event) => setDescription(event.target.value)} />
        </label>

        <button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Creating...' : 'Create project'}</button>
      </form>

      <ul style={listStyle}>
        {projects.map((project) => (
          <li key={project.id}>
            <button
              type="button"
              onClick={() => onSelectProject(project.id)}
              aria-pressed={selectedProjectId === project.id}
              style={{
                width: '100%',
                textAlign: 'left',
                border: selectedProjectId === project.id ? '2px solid #0969da' : '1px solid #d0d7de',
                borderRadius: '10px',
                padding: '0.75rem',
                background: selectedProjectId === project.id ? '#f0f6ff' : '#f6f8fa',
              }}
            >
              <strong>{project.name}</strong>
              <div>{project.host_path}</div>
            </button>
          </li>
        ))}
      </ul>

      {!isLoading && projects.length === 0 ? <p>No projects yet. Register a Compose-safe repository path to begin the workflow.</p> : null}
    </section>
  );
}
