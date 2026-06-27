describe('EHR Nexus Authentication Flows', () => {
  beforeEach(() => {
    cy.visit('/');
  });

  it('should display the login interface with validation placeholders', () => {
    cy.get('input[type="email"]').should('be.visible');
    cy.get('input[type="password"]').should('be.visible');
    cy.get('button[type="submit"]').should('be.visible').and('contain', 'Sign In');
  });

  it('should block logins with incorrect credentials', () => {
    cy.get('input[type="email"]').type('fake@nonexistent.com');
    cy.get('input[type="password"]').type('wrongpassword');
    cy.get('button[type="submit"]').click();
    
    // Toast error indicator should trigger
    cy.contains('Failed to log in').should('be.visible');
  });

  it('should successfully log in as Doctor and show Doctor Dashboard', () => {
    cy.get('input[type="email"]').type('doctor@ehrnexus.com');
    cy.get('input[type="password"]').type('password123'); // seed credentials
    cy.get('button[type="submit"]').click();

    cy.url().should('include', '/dashboard');
    cy.contains('Clinical Activity').should('be.visible');
  });

  it('should allow user logging out from dashboard layout', () => {
    cy.get('input[type="email"]').type('doctor@ehrnexus.com');
    cy.get('input[type="password"]').type('password123');
    cy.get('button[type="submit"]').click();
    
    // Click logout
    cy.contains('Logout').click();
    cy.url().should('eq', Cypress.config().baseUrl + '/');
  });
});
