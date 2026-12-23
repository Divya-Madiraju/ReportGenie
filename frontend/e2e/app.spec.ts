import { expect, test } from '@playwright/test';

test('ReportGenie login screen renders enterprise branding', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Sign in to ReportGenie')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign In' })).toBeVisible();
});
