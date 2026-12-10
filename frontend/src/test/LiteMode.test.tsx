import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { ThemeProvider, useTheme } from '../context/ThemeContext';
import { taxonomyApi } from '../services/taxonomyApi';
import * as httpClient from '../services/httpClient';

const LiteToggleHarness: React.FC = () => {
  const { lowBandwidthMode, toggleLowBandwidthMode } = useTheme();
  return (
    <div>
      <span data-testid="lite-state">{lowBandwidthMode ? 'on' : 'off'}</span>
      <button type="button" onClick={toggleLowBandwidthMode}>
        Toggle Lite
      </button>
    </div>
  );
};

describe('Lite Mode & First-Load Optimization', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-low-bandwidth');
    taxonomyApi.invalidateCache();
    vi.restoreAllMocks();
  });

  it('persists lowBandwidthMode and updates data-low-bandwidth on html element', () => {
    localStorage.setItem('studyshare_low_bandwidth', 'true');

    render(
      <ThemeProvider>
        <LiteToggleHarness />
      </ThemeProvider>
    );

    expect(screen.getByTestId('lite-state')).toHaveTextContent('on');
    expect(document.documentElement.getAttribute('data-low-bandwidth')).toBe('true');

    fireEvent.click(screen.getByRole('button', { name: 'Toggle Lite' }));
    expect(screen.getByTestId('lite-state')).toHaveTextContent('off');
    expect(document.documentElement.getAttribute('data-low-bandwidth')).toBe('false');
    expect(localStorage.getItem('studyshare_low_bandwidth')).toBe('false');
  });

  it('deduplicates concurrent taxonomy requests on initial mount', async () => {
    const spy = vi.spyOn(httpClient, 'apiRequest').mockResolvedValue([
      {
        id: 1,
        code: 'CS201',
        name: 'Data Structures & Algorithms',
        semester: 3,
        units: [],
      },
    ]);

    const [res1, res2] = await Promise.all([
      taxonomyApi.getSubjectsTree(),
      taxonomyApi.getSubjectsTree(),
    ]);

    expect(spy).toHaveBeenCalledTimes(1);
    expect(res1).toHaveLength(1);
    expect(res2).toHaveLength(1);
  });
});
