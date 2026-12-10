import React from 'react';
import { Download, ExternalLink, Eye, FileCode, FileText } from 'lucide-react';
import type { ResourceDetail } from '../../types';

interface PdfPreviewPanelProps {
  resource: ResourceDetail;
  fileUrl: string;
  isPdf: boolean;
  isImage: boolean;
  showPdfPreview: boolean;
  onTogglePdfPreview: () => void;
  isDownloading: boolean;
  onDownload: () => void;
  badgeIcon: React.ReactNode;
  formatFileSize: (bytes: number | null) => string;
}

export const PdfPreviewPanel: React.FC<PdfPreviewPanelProps> = ({
  resource,
  fileUrl,
  isPdf,
  isImage,
  showPdfPreview,
  onTogglePdfPreview,
  isDownloading,
  onDownload,
  badgeIcon,
  formatFileSize,
}) => {
  return (
    <div
      style={{
        backgroundColor: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        overflow: 'hidden',
        marginBottom: '28px',
      }}
    >
      {/* Preview Toolbar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '10px 16px',
          backgroundColor: 'var(--bg-subdued)',
          borderBottom: '1px solid var(--border-subtle)',
          fontSize: '12px',
          fontWeight: 600,
          color: 'var(--text-secondary)',
          flexWrap: 'wrap',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {badgeIcon}
          <span>Document Preview</span>
          {resource.file_size_bytes ? (
            <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>
              ({formatFileSize(resource.file_size_bytes)})
            </span>
          ) : null}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          {isPdf && (
            <button
              type="button"
              onClick={onTogglePdfPreview}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                fontSize: '12px',
                color: 'var(--text-secondary)',
                fontWeight: 600,
                padding: '3px 8px',
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 'var(--radius-sm)',
              }}
            >
              <Eye size={13} aria-hidden="true" />
              {showPdfPreview ? 'Hide Preview' : 'Preview PDF'}
            </button>
          )}
          <a
            href={
              isPdf
                ? `${fileUrl}${fileUrl.includes('?') ? '&' : '?'}inline=true`
                : fileUrl
            }
            target="_blank"
            rel="noopener noreferrer"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              fontSize: '12px',
              color: 'var(--accent-core)',
              fontWeight: 600,
            }}
          >
            <ExternalLink size={13} /> Open in new tab
          </a>
        </div>
      </div>

      {/* Viewer Component */}
      {isPdf ? (
        showPdfPreview ? (
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <div
              className="mobile-pdf-banner"
              style={{
                display: 'none',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '10px 14px',
                backgroundColor: 'var(--bg-subdued)',
                borderBottom: '1px solid var(--border-subtle)',
                fontSize: '12px',
                gap: '8px',
                flexWrap: 'wrap',
              }}
            >
              <span style={{ color: 'var(--text-secondary)' }}>
                Viewing on phone? Open full document:
              </span>
              <a
                href={`${fileUrl}${fileUrl.includes('?') ? '&' : '?'}inline=true`}
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  color: 'var(--accent-core)',
                  fontWeight: 600,
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <span>Full Screen PDF</span>
                <ExternalLink size={12} aria-hidden="true" />
              </a>
            </div>
            <div style={{ width: '100%', height: '580px', backgroundColor: '#525659' }} className="pdf-iframe-container">
              <iframe
                src={`${fileUrl}${fileUrl.includes('?') ? '&' : '?'}inline=true#toolbar=1&navpanes=0`}
                title={`PDF preview of ${resource.title}`}
                style={{ width: '100%', height: '100%', border: 'none' }}
              />
            </div>
          </div>
        ) : (
          <div style={{ padding: '44px 24px', textAlign: 'center' }}>
            <FileCode size={42} style={{ color: 'var(--accent-core)', margin: '0 auto 14px' }} aria-hidden="true" />
            <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '17px', fontWeight: 600, marginBottom: '6px' }}>
              PDF Preview Paused to Save Data
            </h3>
            <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '420px', margin: '0 auto 20px' }}>
              {resource.file_size_bytes
                ? `File size: ${formatFileSize(resource.file_size_bytes)}${resource.page_count ? ` • ${resource.page_count} pages` : ''}. Click below to load the interactive PDF preview or download directly.`
                : 'Click below to load the interactive PDF preview in your browser.'}
            </p>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={onTogglePdfPreview}
                className="daq-btn-primary"
                style={{ padding: '10px 22px', fontSize: '13px' }}
              >
                <Eye size={15} aria-hidden="true" /> Preview PDF
              </button>
              <button
                type="button"
                onClick={onDownload}
                disabled={isDownloading}
                className="daq-btn-secondary"
                style={{ padding: '10px 22px', fontSize: '13px' }}
              >
                <Download size={15} aria-hidden="true" /> Download{resource.file_size_bytes ? ` (${formatFileSize(resource.file_size_bytes)})` : ''}
              </button>
            </div>
          </div>
        )
      ) : isImage ? (
        <div
          style={{
            padding: '24px',
            textAlign: 'center',
            backgroundColor: '#050505',
            borderRadius: 'var(--radius-md)',
          }}
        >
          <img
            src={fileUrl}
            alt={resource.title}
            style={{
              maxWidth: '100%',
              maxHeight: '520px',
              margin: '0 auto',
              objectFit: 'contain',
              borderRadius: '4px',
            }}
          />
        </div>
      ) : resource.type === 'link' ? (
        <div style={{ padding: '36px 24px', textAlign: 'center' }}>
          <div
            style={{
              width: '56px',
              height: '56px',
              borderRadius: '50%',
              backgroundColor: 'var(--accent-tint)',
              color: 'var(--accent-core)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 16px',
            }}
          >
            <ExternalLink size={26} />
          </div>
          <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '18px', fontWeight: 600, marginBottom: '6px' }}>
            External Academic Resource
          </h3>
          <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '440px', margin: '0 auto 20px' }}>
            This material is hosted off-platform at an external repository or shared drive.
          </p>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '10px',
              padding: '8px 16px',
              backgroundColor: 'var(--bg-subdued)',
              border: '1px solid var(--border-subtle)',
              borderRadius: 'var(--radius-sm)',
              fontFamily: 'var(--font-mono)',
              fontSize: '12px',
              color: 'var(--text-secondary)',
              maxWidth: '100%',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              marginBottom: '20px',
            }}
          >
            {resource.file_url}
          </div>
          <div>
            <a
              href={fileUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="daq-btn-primary"
              style={{
                padding: '10px 24px',
                fontSize: '13px',
              }}
            >
              Open External Resource <ExternalLink size={15} />
            </a>
          </div>
        </div>
      ) : (
        <div style={{ padding: '40px 24px', textAlign: 'center' }}>
          <FileText size={48} style={{ color: 'var(--text-muted)', margin: '0 auto 16px' }} />
          <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '17px', fontWeight: 600, marginBottom: '6px' }}>
            Download to Inspect File
          </h3>
          <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '400px', margin: '0 auto 20px' }}>
            This document format ({resource.type.toUpperCase()}) cannot be embedded directly in the browser viewer.
          </p>
          <button
            onClick={onDownload}
            disabled={isDownloading}
            className="daq-btn-primary"
            style={{
              padding: '10px 24px',
              fontSize: '13px',
            }}
          >
            <Download size={16} /> Download File ({formatFileSize(resource.file_size_bytes)})
          </button>
        </div>
      )}
    </div>
  );
};
