describe('Isolated authentication UI', () => {
  beforeEach(() => {
    cy.intercept('POST', '**/accounts:signInWithPassword*', {statusCode: 400, body: {error: {code: 400, message: 'INVALID_LOGIN_CREDENTIALS'}}}).as('deniedLogin');
    cy.intercept('POST', '**/api/v1/auth/password-reset', {
      statusCode: 200,
      body: {status: 'success', message: 'If this email has an account, a password reset link has been requested. Check your inbox and spam folder.'}
    }).as('resetRequest');
    cy.visit('/');
  });

  it('labels sign-in fields and defaults to a shared-device session', () => {
    cy.get('label[for="login-email"]').should('be.visible');
    cy.get('#login-email').should('have.attr', 'type', 'email');
    cy.get('label[for="login-password"]').should('be.visible');
    cy.get('#remember-me').should('not.be.checked');
  });

  it('shows rejected credentials without entering an authorized portal', () => {
    cy.get('#login-email').type('synthetic@example.test');
    cy.get('#login-password').type('synthetic-password');
    cy.get('form button[type="submit"]').click();
    cy.wait('@deniedLogin');
    cy.contains('Invalid email or password.').should('be.visible');
    cy.location('pathname').should('eq', '/');
  });

  it('requests recovery through the mocked EHR Nexus API without sending email', () => {
    cy.get('#login-email').type('synthetic@example.test');
    cy.contains('button', 'Forgot password?').click();
    cy.wait('@resetRequest').its('request.body').should('deep.equal', {email: 'synthetic@example.test'});
    cy.contains('If this email has an account').should('be.visible');
  });
});
