import { expect, test } from '@playwright/test';

test.describe('StudyShare Browser E2E (React + FastAPI)', () => {
  test('student login -> syllabus search -> open PDF -> verification & version history', async ({
    page,
  }) => {
    const requestedChunks: string[] = [];
    page.on('request', (req) => {
      const url = req.url();
      if (url.includes('/assets/') && url.endsWith('.js')) {
        requestedChunks.push(url);
      }
    });

    // 1. Navigate to app and sign in via real /api/auth/login
    await page.goto('/');
    await expect(page).toHaveURL(/\/login/);

    const enterButton = page.getByRole('button', { name: /ENTER PLATFORM/i });
    if (await enterButton.isVisible()) {
      await enterButton.click();
    }

    await page.locator('#login-email').fill('arvind.raman@student.univ.edu');
    await page.locator('#login-password').fill('StudyShare2024!');
    await page.getByRole('button', { name: /AUTHORIZE ACCESS/i }).click();

    // 2. Verify catalog renders from real /api/resources response
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole('heading', { name: 'Find Study Materials' })).toBeVisible();

    // Code-splitting check: Admin and Uploader chunks must NOT be loaded on catalog initial render
    expect(requestedChunks.some((u) => u.includes('AdminDashboardView'))).toBe(false);
    expect(requestedChunks.some((u) => u.includes('UploadView'))).toBe(false);

    // 3. Search for a specific resource ("Dijkstra")
    const searchInput = page.locator('#global-resource-search');
    await searchInput.fill('Dijkstra');

    const targetLink = page
      .getByRole('link', { name: /Dijkstra & Bellman-Ford: 5-Year Solved Exam Question Bank/i })
      .first();
    await expect(targetLink).toBeVisible({ timeout: 10_000 });
    await targetLink.click();

    // 4. Verify resource detail page shows verification badge, version history, and downloadable PDF
    await expect(page).toHaveURL(/\/resources\/\d+/);
    await expect(page.getByText('Faculty verified', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Version History/i })).toBeVisible();
    await expect(page.getByText('v1').first()).toBeVisible();
    await expect(page.getByText(/Includes 2019-2024 university exam papers/i)).toBeVisible();

    const pdfHref = await page.getByRole('link', { name: /Open in new tab/i }).getAttribute('href');
    expect(pdfHref).toMatch(/\/api\/resources\/\d+\/file/);

    const fileRes = await page.request.get(pdfHref!);
    expect(fileRes.status()).toBe(200);
    const body = await fileRes.body();
    expect(body.subarray(0, 5).toString('utf8')).toBe('%PDF-');
  });

  test('Lite Mode skips external Google Fonts & extra cards on first load, and lazy-loads Upload route', async ({
    page,
  }) => {
    const googleFontRequests: string[] = [];
    const loadedUploadChunks: string[] = [];

    page.on('request', (req) => {
      const url = req.url();
      if (url.includes('fonts.googleapis.com') || url.includes('fonts.gstatic.com')) {
        googleFontRequests.push(url);
      }
      if (url.includes('UploadView') && url.endsWith('.js')) {
        loadedUploadChunks.push(url);
      }
    });

    // Enable Lite Mode before navigating so initial page boot uses Lite Mode immediately
    await page.addInitScript(() => {
      localStorage.setItem('studyshare_low_bandwidth', 'true');
      sessionStorage.setItem('studyshare_title_seen', 'true');
    });

    await page.goto('/login');
    await page.locator('#login-email').fill('arvind.raman@student.univ.edu');
    await page.locator('#login-password').fill('StudyShare2024!');
    await page.getByRole('button', { name: /AUTHORIZE ACCESS/i }).click();

    await expect(page.getByRole('heading', { name: 'Find Study Materials' })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('data-low-bandwidth', 'true');

    // Lite Mode must avoid external Google Fonts and secondary landing banners
    expect(googleFontRequests).toHaveLength(0);
    await expect(page.getByText('How to Find Course Materials')).toHaveCount(0);
    await expect(page.getByText('LITE ON')).toBeVisible();
    expect(loadedUploadChunks).toHaveLength(0);

    // Navigating to /upload dynamically loads the UploadView chunk
    await page.getByRole('link', { name: /Upload Notes/i }).first().click();
    await expect(page).toHaveURL(/\/upload/);
    await expect(page.getByRole('heading', { name: /Upload Study Material/i })).toBeVisible();
    expect(loadedUploadChunks.length).toBeGreaterThan(0);
  });
});
