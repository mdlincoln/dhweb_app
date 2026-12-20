const { test, expect } = require('playwright/test');

const staffUsername = 'mdl34-browser-editor';
const staffPassword = 'mdl34-synthetic-password';
const originalTitle = 'MDL-34 seeded editor work';
const updatedTitle = 'MDL-34 work edited through staff UI';
const updatedAuthor = 'Casey Browser';

test('staff can update a seeded work and its authorship', async ({ page }) => {
  await page.route(/https:\/\//, (route) => route.abort());
  await page.goto('/works');
  await expect(page.getByRole('heading', { name: 'Works' })).toBeVisible();

  await page.goto('/accounts/login/');
  await page.getByLabel('Username').fill(staffUsername);
  await page.getByLabel('Password').fill(staffPassword);
  await page.getByRole('button', { name: 'Log in' }).click();
  await expect(page).toHaveURL('http://127.0.0.1:8765/');

  await page.goto('/works');
  await page.getByRole('link', { name: originalTitle }).click();
  await expect(page.getByRole('heading', { name: originalTitle })).toBeVisible();
  await page.getByRole('button', { name: 'Edit authorships' }).click();
  await expect(page).toHaveURL(/\/editor\/works\/\d+\/edit\/authorship/);
  await expect(page.getByRole('heading', { name: `Authorship of "${originalTitle}"` })).toBeVisible();

  await page.getByLabel('First and middle names').fill('Casey');
  await page.getByLabel('Last name').fill('Browser');
  await page.getByRole('button', { name: 'Submit' }).click();
  await expect(page.getByRole('heading', { name: originalTitle })).toBeVisible();
  await expect(page.getByText(updatedAuthor)).toBeVisible();

  await page.getByRole('button', { name: 'Edit authorships' }).click();
  await page.getByRole('link', { name: 'Work Details' }).click();
  await page.getByLabel('Title').fill(updatedTitle);
  await page.getByRole('button', { name: 'Submit' }).click();
  await expect(page.getByRole('heading', { name: updatedTitle })).toBeVisible();
  await expect(page.getByText(updatedAuthor)).toBeVisible();

  await page.reload();
  await expect(page.getByRole('heading', { name: updatedTitle })).toBeVisible();
  await expect(page.getByText(updatedAuthor)).toBeVisible();
});
