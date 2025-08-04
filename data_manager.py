import pandas as pd
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging

class DataManager:
    """Data management class for handling company data operations"""
    
    def __init__(self, data_file: str = "companies_data.json"):
        self.data_file = data_file
        self.logger = logging.getLogger(__name__)
        self.companies = []
        self.load_data()
    
    def load_data(self) -> bool:
        """
        Load company data from file
        
        Returns:
            bool: True if data loaded successfully, False otherwise
        """
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.companies = json.load(f)
                self.logger.info(f"Loaded {len(self.companies)} companies from {self.data_file}")
                return True
            else:
                self.companies = []
                self.logger.info("No existing data file found, starting with empty dataset")
                return True
        except Exception as e:
            self.logger.error(f"Error loading data from {self.data_file}: {str(e)}")
            self.companies = []
            return False
    
    def save_data(self) -> bool:
        """
        Save company data to file
        
        Returns:
            bool: True if data saved successfully, False otherwise
        """
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.companies, f, indent=2, ensure_ascii=False)
            self.logger.info(f"Saved {len(self.companies)} companies to {self.data_file}")
            return True
        except Exception as e:
            self.logger.error(f"Error saving data to {self.data_file}: {str(e)}")
            return False
    
    def add_company(self, company_data: Dict[str, Any]) -> bool:
        """
        Add a new company to the dataset
        
        Args:
            company_data (Dict[str, Any]): Company information
            
        Returns:
            bool: True if company added successfully, False otherwise
        """
        try:
            # Add timestamp if not present
            if 'added_date' not in company_data:
                company_data['added_date'] = datetime.now().isoformat()
            
            # Add unique ID if not present
            if 'id' not in company_data:
                company_data['id'] = len(self.companies) + 1
            
            self.companies.append(company_data)
            self.save_data()
            self.logger.info(f"Added company: {company_data.get('name', 'Unknown')}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error adding company: {str(e)}")
            return False
    
    def update_company(self, company_id: int, updated_data: Dict[str, Any]) -> bool:
        """
        Update an existing company
        
        Args:
            company_id (int): Company ID to update
            updated_data (Dict[str, Any]): Updated company information
            
        Returns:
            bool: True if company updated successfully, False otherwise
        """
        try:
            for i, company in enumerate(self.companies):
                if company.get('id') == company_id:
                    # Update fields
                    self.companies[i].update(updated_data)
                    self.companies[i]['modified_date'] = datetime.now().isoformat()
                    self.save_data()
                    self.logger.info(f"Updated company ID: {company_id}")
                    return True
            
            self.logger.warning(f"Company with ID {company_id} not found")
            return False
            
        except Exception as e:
            self.logger.error(f"Error updating company {company_id}: {str(e)}")
            return False
    
    def delete_company(self, company_id: int) -> bool:
        """
        Delete a company from the dataset
        
        Args:
            company_id (int): Company ID to delete
            
        Returns:
            bool: True if company deleted successfully, False otherwise
        """
        try:
            for i, company in enumerate(self.companies):
                if company.get('id') == company_id:
                    deleted_company = self.companies.pop(i)
                    self.save_data()
                    self.logger.info(f"Deleted company: {deleted_company.get('name', 'Unknown')}")
                    return True
            
            self.logger.warning(f"Company with ID {company_id} not found")
            return False
            
        except Exception as e:
            self.logger.error(f"Error deleting company {company_id}: {str(e)}")
            return False
    
    def get_companies(self, filter_valid_email: bool = False) -> List[Dict[str, Any]]:
        """
        Get all companies with optional filtering
        
        Args:
            filter_valid_email (bool): Whether to filter for valid emails only
            
        Returns:
            List[Dict[str, Any]]: List of companies
        """
        try:
            if filter_valid_email:
                return [company for company in self.companies if company.get('email_valid', False)]
            return self.companies.copy()
        except Exception as e:
            self.logger.error(f"Error getting companies: {str(e)}")
            return []
    
    def search_companies(self, search_term: str, search_fields: List[str] = None) -> List[Dict[str, Any]]:
        """
        Search companies by term in specified fields
        
        Args:
            search_term (str): Term to search for
            search_fields (List[str]): Fields to search in
            
        Returns:
            List[Dict[str, Any]]: List of matching companies
        """
        if search_fields is None:
            search_fields = ['name', 'email', 'country', 'contact_person']
        
        try:
            search_term = search_term.lower()
            results = []
            
            for company in self.companies:
                for field in search_fields:
                    field_value = str(company.get(field, '')).lower()
                    if search_term in field_value:
                        results.append(company)
                        break  # Avoid duplicates
            
            return results
        except Exception as e:
            self.logger.error(f"Error searching companies: {str(e)}")
            return []
    
    def export_to_csv(
        self, 
        filename: str = "importir_kunyit_valid.csv",
        filter_valid_email: bool = True,
        include_validation_details: bool = False
    ) -> bool:
        """
        Export company data to CSV
        
        Args:
            filename (str): Output filename
            filter_valid_email (bool): Whether to export only valid emails
            include_validation_details (bool): Whether to include validation details
            
        Returns:
            bool: True if export successful, False otherwise
        """
        try:
            companies = self.get_companies(filter_valid_email)
            
            if not companies:
                self.logger.warning("No companies to export")
                return False
            
            # Convert to DataFrame
            df = pd.DataFrame(companies)
            
            # Remove validation details if not requested
            if not include_validation_details and 'validation_details' in df.columns:
                df = df.drop(columns=['validation_details'])
            
            # Export to CSV
            df.to_csv(filename, index=False, encoding='utf-8')
            
            self.logger.info(f"Exported {len(companies)} companies to {filename}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error exporting to CSV: {str(e)}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the dataset
        
        Returns:
            Dict[str, Any]: Statistics dictionary
        """
        try:
            total_companies = len(self.companies)
            
            if total_companies == 0:
                return {
                    'total_companies': 0,
                    'valid_emails': 0,
                    'invalid_emails': 0,
                    'validation_rate': 0.0,
                    'countries': {},
                    'recent_additions': []
                }
            
            valid_emails = sum(1 for company in self.companies if company.get('email_valid', False))
            invalid_emails = total_companies - valid_emails
            validation_rate = (valid_emails / total_companies) * 100 if total_companies > 0 else 0
            
            # Count by countries
            countries = {}
            for company in self.companies:
                country = company.get('country', 'Unknown')
                countries[country] = countries.get(country, 0) + 1
            
            # Get recent additions (last 10)
            recent_additions = sorted(
                self.companies,
                key=lambda x: x.get('added_date', ''),
                reverse=True
            )[:10]
            
            return {
                'total_companies': total_companies,
                'valid_emails': valid_emails,
                'invalid_emails': invalid_emails,
                'validation_rate': validation_rate,
                'countries': countries,
                'recent_additions': recent_additions
            }
            
        except Exception as e:
            self.logger.error(f"Error calculating statistics: {str(e)}")
            return {}
    
    def validate_company_data(self, company_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate company data before adding/updating
        
        Args:
            company_data (Dict[str, Any]): Company data to validate
            
        Returns:
            Dict[str, Any]: Validation results
        """
        errors = []
        warnings = []
        
        # Required fields
        required_fields = ['name', 'email']
        for field in required_fields:
            if not company_data.get(field):
                errors.append(f"Missing required field: {field}")
        
        # Email format check (basic)
        email = company_data.get('email', '')
        if email and '@' not in email:
            errors.append("Invalid email format")
        
        # Phone number check (basic)
        phone = company_data.get('phone', '')
        if phone and len(phone) < 5:
            warnings.append("Phone number seems too short")
        
        return {
            'is_valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
