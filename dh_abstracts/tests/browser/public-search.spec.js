const { test, expect } = require('playwright/test');

test('anonymous visitor can search for and open a seeded public work', async ({ page }) => {
  await page.route(/https:\/\//, (route) => route.abort());
  await page.goto('/works');
  await expect(page.getByRole('heading', { name: 'Works' })).toBeVisible();

  const workRows = page.locator('li.work');
  await expect(workRows.filter({ hasText: 'MDL-20 deterministic search lighthouse' })).toHaveCount(1);
  await expect(workRows.filter({ hasText: 'MDL-20 search decoy record' })).toHaveCount(1);

  await page.locator('#id_text').fill('quartzorbitvelvet');
  await page.getByRole('button', { name: 'Filter' }).click();

  await expect(page.locator('#id_text')).toHaveValue('quartzorbitvelvet');
  await expect(workRows).toHaveCount(1);
  await expect(workRows.filter({ hasText: 'MDL-20 search decoy record' })).toHaveCount(0);
  const result = page.getByRole('link', { name: 'MDL-20 deterministic search lighthouse' });
  await expect(result).toBeVisible();
  await result.click();

  await expect(page).toHaveURL(/\/works\/\d+$/);
  await expect(page.getByRole('heading', { name: 'MDL-20 deterministic search lighthouse' })).toBeVisible();
  await expect(page.getByText('A local fixture containing the body-only phrase quartzorbitvelvet for public search verification.')).toBeVisible();
  await expect(page.getByText('This work is not licensed for republication and is hidden to the public.')).toHaveCount(0);
});
