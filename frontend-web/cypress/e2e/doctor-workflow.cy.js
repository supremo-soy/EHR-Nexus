// Authenticated clinical behavior is covered by React contracts and real
// Firestore workflow tests. Browser smoke tests never use live clinic accounts.
describe('Protected clinical navigation', () => {
  it('returns an unauthenticated workspace visitor to accessible narrow-screen sign-in', () => {
    cy.viewport(390, 844);
    cy.visit('/workspace/synthetic-patient/consultation');
    cy.location('pathname').should('eq', '/');
    cy.get('#login-email').should('be.visible');
    cy.get('#login-password').should('be.visible');
    cy.get('form button[type="submit"]').should('be.visible');
  });
});
