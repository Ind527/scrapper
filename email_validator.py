import re
import dns.resolver
import smtplib
import socket
from typing import Dict, Any
import logging

class EmailValidator:
    """Email validation class with multiple validation methods"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def validate_syntax(self, email: str) -> bool:
        """
        Validate email syntax using regex
        
        Args:
            email (str): Email address to validate
            
        Returns:
            bool: True if syntax is valid, False otherwise
        """
        try:
            # Basic email regex pattern
            pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            
            # Additional checks
            if not email or len(email) > 254:
                return False
            
            # Check for basic structure
            if email.count('@') != 1:
                return False
            
            local, domain = email.split('@')
            
            # Check local part length
            if len(local) == 0 or len(local) > 64:
                return False
            
            # Check domain part length
            if len(domain) == 0 or len(domain) > 253:
                return False
            
            # Check regex match
            return bool(re.match(pattern, email))
            
        except Exception as e:
            self.logger.error(f"Error validating email syntax for {email}: {str(e)}")
            return False
    
    def validate_mx_record(self, email: str) -> bool:
        """
        Validate email domain by checking MX records
        
        Args:
            email (str): Email address to validate
            
        Returns:
            bool: True if MX records exist, False otherwise
        """
        try:
            domain = email.split('@')[1]
            
            # Query MX records
            mx_records = dns.resolver.resolve(domain, 'MX')
            
            # Check if any MX records exist
            return len(mx_records) > 0
            
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.Timeout, Exception) as e:
            self.logger.error(f"Error checking MX records for {email}: {str(e)}")
            return False
    
    def validate_smtp(self, email: str, timeout: int = 10) -> bool:
        """
        Validate email by attempting SMTP connection
        
        Args:
            email (str): Email address to validate
            timeout (int): Connection timeout in seconds
            
        Returns:
            bool: True if SMTP validation passes, False otherwise
        """
        try:
            domain = email.split('@')[1]
            
            # Get MX records first
            mx_records = dns.resolver.resolve(domain, 'MX')
            mx_record = str(mx_records[0].exchange)
            
            # Create SMTP connection
            with smtplib.SMTP(timeout=timeout) as server:
                server.connect(mx_record, 25)
                server.helo('example.com')  # Use a generic domain for HELO
                server.mail('test@example.com')  # Sender
                
                # Try to validate recipient
                code, message = server.rcpt(email)
                
                # SMTP codes 250 and 251 indicate success
                return code in [250, 251]
                
        except (socket.timeout, socket.gaierror, smtplib.SMTPException, Exception) as e:
            self.logger.error(f"Error in SMTP validation for {email}: {str(e)}")
            return False
    
    def validate_email_comprehensive(
        self, 
        email: str, 
        check_syntax: bool = True,
        check_mx: bool = True,
        check_smtp: bool = False
    ) -> Dict[str, Any]:
        """
        Comprehensive email validation with multiple checks
        
        Args:
            email (str): Email address to validate
            check_syntax (bool): Whether to check syntax
            check_mx (bool): Whether to check MX records
            check_smtp (bool): Whether to perform SMTP validation
            
        Returns:
            Dict[str, Any]: Validation results with details
        """
        results = {
            'email': email,
            'is_valid': True,
            'checks_performed': [],
            'details': {}
        }
        
        # Syntax validation
        if check_syntax:
            results['checks_performed'].append('syntax')
            syntax_valid = self.validate_syntax(email)
            results['details']['syntax'] = {
                'valid': syntax_valid,
                'message': 'Valid email syntax' if syntax_valid else 'Invalid email syntax'
            }
            if not syntax_valid:
                results['is_valid'] = False
                return results  # No point continuing if syntax is invalid
        
        # MX record validation
        if check_mx:
            results['checks_performed'].append('mx_record')
            mx_valid = self.validate_mx_record(email)
            results['details']['mx_record'] = {
                'valid': mx_valid,
                'message': 'MX records found' if mx_valid else 'No MX records found'
            }
            if not mx_valid:
                results['is_valid'] = False
        
        # SMTP validation
        if check_smtp and results['is_valid']:  # Only if previous checks passed
            results['checks_performed'].append('smtp')
            smtp_valid = self.validate_smtp(email)
            results['details']['smtp'] = {
                'valid': smtp_valid,
                'message': 'SMTP validation passed' if smtp_valid else 'SMTP validation failed'
            }
            if not smtp_valid:
                results['is_valid'] = False
        
        return results
    
    def batch_validate_emails(
        self, 
        emails: list, 
        check_syntax: bool = True,
        check_mx: bool = True,
        check_smtp: bool = False,
        progress_callback=None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Validate multiple emails in batch
        
        Args:
            emails (list): List of email addresses to validate
            check_syntax (bool): Whether to check syntax
            check_mx (bool): Whether to check MX records
            check_smtp (bool): Whether to perform SMTP validation
            progress_callback: Optional callback function for progress updates
            
        Returns:
            Dict[str, Dict[str, Any]]: Validation results for each email
        """
        results = {}
        total_emails = len(emails)
        
        for i, email in enumerate(emails):
            if progress_callback:
                progress_callback(i + 1, total_emails, email)
            
            results[email] = self.validate_email_comprehensive(
                email, check_syntax, check_mx, check_smtp
            )
        
        return results
