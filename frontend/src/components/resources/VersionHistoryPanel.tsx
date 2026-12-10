import React from 'react';
import { CheckCircle2, Clock, Download, History, ShieldCheck, Upload, X } from 'lucide-react';
import type { ResourceDetail } from '../../types';

interface VersionHistoryPanelProps {
  resource: ResourceDetail;
  isOwnerOrAdmin: boolean;
  showNewVersionForm: boolean;
  onShowNewVersionForm: (show: boolean) => void;
  newVersionUrl: string;
  onChangeNewVersionUrl: (value: string) => void;
  newVersionFileRef: React.RefObject<HTMLInputElement | null>;
  onChangeNewVersionFile: (file: File | null) => void;
  newVersionChangelog: string;
  onChangeNewVersionChangelog: (value: string) => void;
  newVersionPageCount: number | '';
  onChangeNewVersionPageCount: (value: number | '') => void;
  isUploadingVersion: boolean;
  versionUploadError: string | null;
  versionUploadSuccess: string | null;
  onSubmitNewVersion: (e: React.FormEvent) => void;
  resolveFileUrl: (url: string) => string;
  formatDate: (dateString: string) => string;
  formatFileSize: (bytes: number | null) => string;
}

export const VersionHistoryPanel: React.FC<VersionHistoryPanelProps> = ({
  resource,
  isOwnerOrAdmin,
  showNewVersionForm,
  onShowNewVersionForm,
  newVersionUrl,
  onChangeNewVersionUrl,
  newVersionFileRef,
  onChangeNewVersionFile,
  newVersionChangelog,
  onChangeNewVersionChangelog,
  newVersionPageCount,
  onChangeNewVersionPageCount,
  isUploadingVersion,
  versionUploadError,
  versionUploadSuccess,
  onSubmitNewVersion,
  resolveFileUrl,
  formatDate,
  formatFileSize,
}) => {
  return (
    <div
      style={{
        backgroundColor: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        padding: '20px 24px',
        marginBottom: '28px',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <History size={18} style={{ color: 'var(--accent-core)' }} />
          <h2 style={{ fontFamily: 'var(--font-display)', fontSize: '17px', fontWeight: 600, color: 'var(--text-primary)' }}>
            Version History ({resource.versions.length})
          </h2>
        </div>

        {isOwnerOrAdmin && !showNewVersionForm && (
          <button
            type="button"
            onClick={() => onShowNewVersionForm(true)}
            aria-label="Upload new version of this resource"
            className="touch-target"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '12px',
              fontWeight: 600,
              color: 'var(--accent-core)',
              backgroundColor: 'var(--accent-tint)',
              padding: '6px 12px',
              borderRadius: 'var(--radius-sm)',
            }}
          >
            <Upload size={14} aria-hidden="true" /> Upload New Version
          </button>
        )}
      </div>

      {/* Inline New Version Upload Form */}
      {showNewVersionForm && (
        <form
          onSubmit={onSubmitNewVersion}
          style={{
            backgroundColor: 'var(--bg-subdued)',
            border: '1px solid var(--border-strong)',
            borderRadius: 'var(--radius-sm)',
            padding: '18px',
            marginBottom: '20px',
            display: 'flex',
            flexDirection: 'column',
            gap: '14px',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>
              Upload New Version (v{(resource.current_version?.version_number || 1) + 1})
            </h3>
            <button
              type="button"
              onClick={() => onShowNewVersionForm(false)}
              aria-label="Cancel new version upload"
              className="touch-target"
              style={{ padding: '4px' }}
            >
              <X size={16} style={{ color: 'var(--text-muted)' }} aria-hidden="true" />
            </button>
          </div>

          {versionUploadError && (
            <div style={{ fontSize: '13px', color: 'var(--status-danger)' }}>
              {versionUploadError}
            </div>
          )}

          {resource.type === 'link' ? (
            <div>
              <label
                htmlFor="new-version-url"
                style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '4px' }}
              >
                Updated Outbound URL <span style={{ color: 'var(--accent-core)' }}>*</span>
              </label>
              <input
                id="new-version-url"
                type="url"
                placeholder="https://..."
                value={newVersionUrl}
                onChange={(e) => onChangeNewVersionUrl(e.target.value)}
                required
                style={{ width: '100%' }}
              />
            </div>
          ) : (
            <div>
              <label
                htmlFor="new-version-file"
                style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '4px' }}
              >
                Replacement Document File <span style={{ color: 'var(--accent-core)' }}>*</span>
              </label>
              <input
                id="new-version-file"
                ref={newVersionFileRef}
                type="file"
                aria-label="Select replacement document file"
                onChange={(e) => onChangeNewVersionFile(e.target.files ? e.target.files[0] : null)}
                style={{ width: '100%', fontSize: '13px' }}
              />
            </div>
          )}

          <div>
            <label
              htmlFor="new-version-changelog"
              style={{ display: 'block', fontSize: '12px', fontWeight: 600, marginBottom: '4px' }}
            >
              Changelog Note <span style={{ color: 'var(--accent-core)' }}>*</span>
            </label>
            <input
              id="new-version-changelog"
              type="text"
              placeholder="e.g. Corrected theorem derivation on page 4, added 2024 solutions"
              value={newVersionChangelog}
              onChange={(e) => onChangeNewVersionChangelog(e.target.value)}
              required
              style={{ width: '100%' }}
            />
          </div>

          <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
            {resource.type !== 'link' && (
              <div style={{ width: '140px' }}>
                <input
                  type="number"
                  placeholder="Page count"
                  aria-label="Estimated page count"
                  value={newVersionPageCount}
                  onChange={(e) => onChangeNewVersionPageCount(e.target.value === '' ? '' : Number(e.target.value))}
                  style={{ width: '100%' }}
                />
              </div>
            )}

            <div style={{ display: 'flex', gap: '8px', marginLeft: 'auto' }}>
              <button
                type="button"
                onClick={() => onShowNewVersionForm(false)}
                style={{
                  padding: '6px 14px',
                  fontSize: '12px',
                  border: '1px solid var(--border-subtle)',
                  borderRadius: 'var(--radius-sm)',
                }}
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isUploadingVersion}
                className="daq-btn-primary"
                style={{
                  padding: '7px 20px',
                  fontSize: '12px',
                }}
              >
                {isUploadingVersion ? 'Uploading...' : 'Publish Version'}
              </button>
            </div>
          </div>
        </form>
      )}

      {versionUploadSuccess && (
        <div
          style={{
            padding: '10px 14px',
            backgroundColor: 'var(--status-verified-bg)',
            border: '1px solid var(--status-verified)',
            borderRadius: 'var(--radius-sm)',
            fontSize: '13px',
            color: 'var(--status-verified)',
            marginBottom: '16px',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <CheckCircle2 size={16} /> {versionUploadSuccess}
        </div>
      )}

      {/* Versions List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {[...resource.versions]
          .sort((a, b) => b.version_number - a.version_number)
          .map((ver) => {
            const isActive = resource.current_version?.id === ver.id;
            const verUrl = resolveFileUrl(ver.download_url || ver.file_url);

            return (
              <div
                key={ver.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '12px 16px',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: isActive ? 'var(--bg-subdued)' : 'transparent',
                  border: `1px solid ${isActive ? 'var(--border-strong)' : 'var(--border-subtle)'}`,
                  gap: '12px',
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px', flexWrap: 'wrap' }}>
                    <span
                      style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '12px',
                        fontWeight: 700,
                        color: 'var(--text-primary)',
                      }}
                    >
                      v{ver.version_number}
                    </span>
                    {isActive && (
                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: '10px',
                          fontWeight: 700,
                          padding: '1px 6px',
                          borderRadius: '2px',
                          backgroundColor: 'var(--status-verified-bg)',
                          color: 'var(--status-verified)',
                        }}
                      >
                        CURRENT
                      </span>
                    )}
                    {ver.is_verified ? (
                      <span
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          fontSize: '11px',
                          fontWeight: 600,
                          padding: '1px 7px',
                          borderRadius: 'var(--radius-sm)',
                          backgroundColor: 'var(--status-verified-bg)',
                          color: 'var(--status-verified)',
                        }}
                      >
                        <ShieldCheck size={11} aria-hidden="true" /> Faculty verified · v{ver.version_number}
                      </span>
                    ) : isActive ? (
                      <span
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          fontSize: '11px',
                          fontWeight: 600,
                          padding: '1px 7px',
                          borderRadius: 'var(--radius-sm)',
                          backgroundColor: 'var(--bg-muted)',
                          color: 'var(--text-secondary)',
                        }}
                      >
                        <Clock size={11} aria-hidden="true" /> Awaiting review
                      </span>
                    ) : null}
                    <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                      {formatDate(ver.created_at)}
                    </span>
                    {ver.file_size_bytes ? (
                      <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                        • {formatFileSize(ver.file_size_bytes)}
                      </span>
                    ) : null}
                    {ver.page_count ? (
                      <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                        • {ver.page_count} pages
                      </span>
                    ) : null}
                  </div>
                  <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                    {ver.changelog || 'No changelog description provided.'}
                  </div>
                </div>

                <a
                  href={verUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '6px 12px',
                    fontSize: '12px',
                    fontWeight: 600,
                    color: 'var(--accent-core)',
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: 'var(--bg-surface)',
                    flexShrink: 0,
                  }}
                >
                  <Download size={13} /> Get File
                </a>
              </div>
            );
          })}
      </div>
    </div>
  );
};
