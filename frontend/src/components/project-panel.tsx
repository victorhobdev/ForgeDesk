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

export function ProjectPanel({
  projects,
  selectedProjectId,
  isLoading,
  error,
  onSelectProject,
  onCreateProject,
}: ProjectPanelProps) {
  const [showForm, setShowForm] = useState(false);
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
      setShowForm(false);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="panel" aria-labelledby="project-panel-heading">
      <div className="panel__header">
        <h2 id="project-panel-heading" className="panel__title">Projects</h2>
        <button
          type="button"
          className="panel__add-btn"
          onClick={() => setShowForm(!showForm)}
          aria-label="Add project"
        >
          {showForm ? '−' : '+'}
        </button>
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      {showForm ? (
        <form onSubmit={handleSubmit} className="inline-form">
          <input
            className="inline-form__input"
            aria-label="Project name"
            placeholder="Project name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <input
            className="inline-form__input"
            aria-label="Host path"
            placeholder="Host path"
            value={hostPath}
            onChange={(e) => setHostPath(e.target.value)}
            required
          />
          <input
            className="inline-form__input"
            aria-label="Container path"
            placeholder="Container path"
            value={containerPath}
            onChange={(e) => setContainerPath(e.target.value)}
            required
          />
          <textarea
            className="inline-form__input"
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
          />
          <button
            type="submit"
            className="git__btn git__btn--primary"
            disabled={isSubmitting}
          >
            {isSubmitting ? 'Creating…' : 'Create project'}
          </button>
        </form>
      ) : null}

      {isLoading ? <p className="loading-text">Loading…</p> : null}

      <ul className="item-list">
        {projects.map((project) => (
          <li key={project.id}>
            <button
              type="button"
              onClick={() => onSelectProject(project.id)}
              aria-pressed={selectedProjectId === project.id}
              className={`item-btn${selectedProjectId === project.id ? ' item-btn--selected' : ''}`}
            >
              <span className="item-btn__icon">📁</span>
              <span>
                <span className="item-btn__text">{project.name}</span>
                <span className="item-btn__sub">{project.host_path}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>

      {!isLoading && projects.length === 0 ? (
        <p className="loading-text">No projects yet.</p>
      ) : null}
    </div>
  );
}
