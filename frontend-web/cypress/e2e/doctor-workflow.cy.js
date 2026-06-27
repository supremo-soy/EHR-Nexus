describe('EHR Nexus Doctor Consultation Workflow', () => {
  beforeEach(() => {
    // Standard auth login before workflow testing
    cy.visit('/');
    cy.get('input[type="email"]').type('doctor@ehrnexus.com');
    cy.get('input[type="password"]').type('password123');
    cy.get('button[type="submit"]').click();
    cy.url().should('include', '/dashboard');
  });

  it('should navigate to patient directory and open consultation workspace', () => {
    cy.contains('Patients').click();
    cy.url().should('include', '/dashboard/patients');

    // Click on the first patient record item to launch workspace
    cy.get('.cursor-pointer').first().click();
    
    // Verify clinical overview is loaded
    cy.contains('Patient Overview').should('be.visible');
    cy.contains('Physiological Telemetry Trends').should('be.visible');
  });

  it('should run SOAP consult entry and fetch AI diagnostic correlations', () => {
    cy.contains('Patients').click();
    cy.get('.cursor-pointer').first().click();
    
    // Navigate to consultation stepper
    cy.contains('Consultation (SOAP)').click();
    
    // Fill in subjective note
    cy.get('textarea[placeholder*="subjective"]').type('Patient reports fever, cough, and shortness of breath.');
    cy.get('textarea[placeholder*="objective"]').type('BP: 120/80, HR: 82, Temp: 38.5 C');
    
    // Click diagnostic engine step
    cy.contains('Diagnostic Engine').click();
    
    // Wait for async correlation process task completion
    cy.contains('Diagnostic Insights', { timeout: 10000 }).should('be.visible');
    cy.contains('10-Year ASCVD Risk Score').should('be.visible');
  });
});
