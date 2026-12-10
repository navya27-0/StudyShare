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
      await enterButton.click({ timeout: 5_000 }).catch(() => {});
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
    await expect(page.getByText(/Faculty verified/).first()).toBeVisible();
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

  test('three-role workflow: student uploads v1 -> moderator verifies -> student publishes v2 -> peer sees v2 awaiting review', async ({
    browser,
  }) => {
    test.setTimeout(120_000);
    const pdfV1 = Buffer.from('%PDF-1.4\n% Three-role E2E v1\n1 0 obj <<>> endobj\n%%EOF');
    const pdfV2 = Buffer.from('%PDF-1.4\n% Three-role E2E v2\n1 0 obj <<>> endobj\n%%EOF');
    const uniqueTitle = `E2E Revision Trust Flow ${Date.now()}`;

    const signIn = async (
      context: Awaited<ReturnType<typeof browser.newContext>>,
      email: string,
      password: string,
    ) => {
      const p = await context.newPage();
      await p.addInitScript(() => {
        sessionStorage.setItem('studyshare_title_seen', 'true');
      });
      await p.goto('/login');
      await p.locator('#login-email').fill(email);
      await p.locator('#login-password').fill(password);
      await p.getByRole('button', { name: /AUTHORIZE ACCESS/i }).click();
      await expect(p).toHaveURL(/\/$/);
      return p;
    };

    // 1. Student uploads v1
    const studentCtx = await browser.newContext();
    const studentPage = await signIn(studentCtx, 'arvind.raman@student.univ.edu', 'StudyShare2024!');
    await studentPage.goto('/upload');
    await expect(studentPage.getByRole('heading', { name: /Upload Study Material/i })).toBeVisible();

    await studentPage.locator('#upload-course-select').selectOption({ index: 1 });
    await studentPage.locator('#upload-unit-select').selectOption({ index: 1 });
    await studentPage.locator('#upload-topic-select').selectOption({ index: 1 });

    await studentPage.locator('input[type="file"]').setInputFiles({
      name: 'trust_flow_v1.pdf',
      mimeType: 'application/pdf',
      buffer: pdfV1,
    });
    await studentPage.locator('#upload-resource-title').fill(uniqueTitle);
    await studentPage.locator('#upload-semester-number').fill('4');
    await studentPage.getByRole('button', { name: /Publish Study Material/i }).click();

    await expect(studentPage).toHaveURL(/\/resources\/\d+/, { timeout: 15_000 });
    const resourceUrl = studentPage.url();
    await expect(studentPage.getByText('Awaiting review').first()).toBeVisible({ timeout: 10_000 });

    // 2. Faculty moderator signs in and verifies v1 in the UI
    const modCtx = await browser.newContext();
    const modPage = await signIn(modCtx, 'prof.sharma@university.edu', 'StudyShare2024!');
    await modPage.goto(resourceUrl);
    await expect(modPage.getByRole('heading', { name: uniqueTitle })).toBeVisible({ timeout: 15_000 });
    await expect(modPage.getByRole('button', { name: /Verify v1/i })).toBeVisible({ timeout: 10_000 });
    await modPage.getByRole('button', { name: /Verify v1/i }).click();
    await expect(modPage.getByText('Faculty verified · v1').first()).toBeVisible({ timeout: 10_000 });
    await modCtx.close();

    // 3. Original student publishes v2
    await studentPage.reload();
    await expect(studentPage.getByText('Faculty verified · v1').first()).toBeVisible({ timeout: 15_000 });
    await studentPage.getByRole('button', { name: /Upload new version of this resource/i }).click();
    await studentPage.locator('#new-version-file').setInputFiles({
      name: 'trust_flow_v2.pdf',
      mimeType: 'application/pdf',
      buffer: pdfV2,
    });
    await studentPage.locator('#new-version-changelog').fill('Updated v2 with corrected derivations');
    await studentPage.getByRole('button', { name: /Publish Version/i }).click();
    await expect(studentPage.getByText(/Version 2 uploaded successfully/i).first()).toBeVisible({ timeout: 15_000 });
    await studentCtx.close();

    // 4. Peer student opens the resource: v2 shows Awaiting review while v1 retains Faculty verified · v1
    const peerCtx = await browser.newContext();
    const peerPage = await signIn(peerCtx, 'sneha.rao@student.univ.edu', 'StudyShare2024!');
    await peerPage.goto(resourceUrl);
    await expect(peerPage.getByRole('heading', { name: uniqueTitle })).toBeVisible({ timeout: 15_000 });
    await expect(peerPage.getByText('Awaiting review').first()).toBeVisible({ timeout: 10_000 });
    await expect(peerPage.getByText('Faculty verified · v1')).toBeVisible({ timeout: 10_000 });
    await peerCtx.close();
  });
});
