"""
Smart Payment Import Mapper
Automatically detects and maps various file formats to payment system fields
"""

from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime, date
import re
import pandas as pd
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)

@dataclass
class FieldMapping:
    """Represents a field mapping configuration"""
    source_field: str
    target_field: str
    transform_function: Optional[str] = None
    default_value: Optional[Any] = None
    validation_rules: Optional[List[str]] = None
    confidence: float = 0.0

@dataclass
class MappingResult:
    """Result of the mapping detection process"""
    detected_mappings: List[FieldMapping]
    confidence_score: float
    missing_required_fields: List[str]
    suggested_defaults: Dict[str, Any]
    warnings: List[str]
    errors: List[str]

class SmartPaymentMapper:
    """Intelligent payment field mapper with auto-detection capabilities"""

    def __init__(self):
        # Define the standard payment system fields
        self.target_fields = {
            # Required fields
            'student_id': {
                'required': True,
                'type': 'string',
                'aliases': [
                    'student_id', 'student_number', 'student_code', 'studentid', 'student_no',
                    'reg', 'registration', 'registration_number', 'registrationnumber',
                    'id', 'student', 'learner_id', 'pupil_id'
                ]
            },
            'amount': {
                'required': True,
                'type': 'decimal',
                'aliases': [
                    'amount', 'fee', 'payment', 'total', 'cost', 'price', 'sum',
                    'quarter_fee', 'quarterly_fee', 'quarterfee', 'quarter fee',
                    'tuition', 'tuition_fee', 'tuitionfee', 'tuition fee',
                    'req', 'registration_fee', 'registrationfee', 'registration fee',
                    'payment_amount', 'fee_amount', 'total_amount'
                ]
            },
            'payment_date': {
                'required': True,
                'type': 'date',
                'aliases': ['payment_date', 'date', 'paid_date', 'transaction_date', 'created_at']
            },
            'payment_method': {
                'required': True,
                'type': 'string',
                'aliases': ['payment_method', 'method', 'payment_type', 'pay_method']
            },
            'fee_category_name': {
                'required': True,
                'type': 'string',
                'aliases': ['fee_category', 'category', 'fee_type', 'fee_name', 'description']
            },
            'branch_id': {
                'required': True,
                'type': 'string',
                'aliases': [
                    'branch_id', 'branch', 'location', 'campus', 'site',
                    'school', 'branch_name', 'school_name', 'center',
                    'facility', 'office'
                ]
            },

            # Optional fields
            'student_name': {
                'required': False,
                'type': 'string',
                'aliases': [
                    'name', 'student_name', 'full_name', 'student_full_name',
                    'studentname', 'fullname', 'student', 'learner_name',
                    'pupil_name', 'child_name', 'first_name', 'last_name'
                ]
            },
            'grade': {
                'required': False,
                'type': 'string',
                'aliases': [
                    'grade', 'class', 'level', 'year', 'standard',
                    'form', 'section', 'division', 'stream', 'grade_level',
                    'class_name', 'academic_level'
                ]
            },
            'receipt_no': {
                'required': False,
                'type': 'string',
                'aliases': ['receipt_no', 'receipt', 'reference', 'ref', 'transaction_id']
            },
            'discount_amount': {
                'required': False,
                'type': 'decimal',
                'aliases': ['discount', 'discount_amount', 'deduction']
            },
            'remarks': {
                'required': False,
                'type': 'string',
                'aliases': ['remarks', 'notes', 'comments', 'description']
            }
        }

        # Default values for common scenarios
        self.common_defaults = {
            'payment_method': 'cash',
            'payment_date': datetime.now().strftime('%Y-%m-%d'),
            'fee_category_name': 'Quarter Fee',
            'discount_amount': 0
        }

    def analyze_file_structure(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze the structure of uploaded file"""

        analysis = {
            'shape': df.shape,
            'columns': list(df.columns),
            'data_types': df.dtypes.to_dict(),
            'sample_data': df.head().to_dict('records'),
            'missing_values': df.isnull().sum().to_dict(),
            'unique_values': {}
        }

        # Analyze unique values for categorical columns
        for col in df.columns:
            unique_count = df[col].nunique()
            if unique_count <= 20:  # Only for categorical-like columns
                analysis['unique_values'][col] = df[col].unique().tolist()

        return analysis

    def calculate_field_similarity(self, source_field: str, target_aliases: List[str]) -> float:
        """Calculate similarity between source field and target field aliases with enhanced matching"""

        source_normalized = self._normalize_field_name(source_field)
        max_similarity = 0.0

        for alias in target_aliases:
            alias_normalized = self._normalize_field_name(alias)

            # Check for exact match first
            if source_normalized == alias_normalized:
                return 1.0

            # Check for partial containment (higher weight)
            if alias_normalized in source_normalized or source_normalized in alias_normalized:
                max_similarity = max(max_similarity, 0.8)

            # Check sequence similarity
            sequence_similarity = SequenceMatcher(None, source_normalized, alias_normalized).ratio()
            max_similarity = max(max_similarity, sequence_similarity)

            # Check for common patterns (space/underscore variations)
            source_patterns = [
                source_normalized,
                source_normalized.replace('_', ''),
                source_normalized.replace(' ', ''),
                source_field.lower().replace(' ', '_').replace('-', '_')
            ]

            alias_patterns = [
                alias_normalized,
                alias_normalized.replace('_', ''),
                alias_normalized.replace(' ', ''),
                alias.lower().replace(' ', '_').replace('-', '_')
            ]

            for src_pattern in source_patterns:
                for alias_pattern in alias_patterns:
                    if src_pattern == alias_pattern:
                        max_similarity = max(max_similarity, 0.9)
                    elif src_pattern in alias_pattern or alias_pattern in src_pattern:
                        max_similarity = max(max_similarity, 0.7)

        return max_similarity

    def _normalize_field_name(self, field_name: str) -> str:
        """Normalize field name for comparison with enhanced cleaning"""
        # Convert to lowercase
        normalized = field_name.lower().strip()

        # Remove common prefixes/suffixes that might interfere
        prefixes_to_remove = ['student_', 'pupil_', 'learner_']
        suffixes_to_remove = ['_name', '_id', '_number', '_no']

        for prefix in prefixes_to_remove:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):]
                break

        for suffix in suffixes_to_remove:
            if normalized.endswith(suffix):
                normalized = normalized[:-len(suffix)]
                break

        # Normalize special characters and spaces
        normalized = re.sub(r'[\s_\-]+', '', normalized)
        normalized = re.sub(r'[^a-z0-9]', '', normalized)

        return normalized

    def detect_mappings(self, columns: List[str]) -> MappingResult:
        """Automatically detect field mappings"""

        detected_mappings = []
        missing_required = []
        warnings = []
        errors = []
        total_confidence = 0.0

        # Try to map each target field
        for target_field, config in self.target_fields.items():
            best_match = None
            best_confidence = 0.0

            # Find best matching source column
            for source_col in columns:
                confidence = self.calculate_field_similarity(source_col, config['aliases'])

                if confidence > best_confidence and confidence > 0.6:  # Minimum confidence threshold
                    best_confidence = confidence
                    best_match = source_col

            if best_match:
                mapping = FieldMapping(
                    source_field=best_match,
                    target_field=target_field,
                    confidence=best_confidence
                )
                detected_mappings.append(mapping)
                total_confidence += best_confidence
            elif config['required']:
                missing_required.append(target_field)

        # Calculate overall confidence
        confidence_score = total_confidence / len(self.target_fields) if self.target_fields else 0.0

        # Generate suggested defaults for missing required fields
        suggested_defaults = {}
        for missing_field in missing_required:
            if missing_field in self.common_defaults:
                suggested_defaults[missing_field] = self.common_defaults[missing_field]
            else:
                warnings.append(f"No default available for required field: {missing_field}")

        return MappingResult(
            detected_mappings=detected_mappings,
            confidence_score=confidence_score,
            missing_required_fields=missing_required,
            suggested_defaults=suggested_defaults,
            warnings=warnings,
            errors=errors
        )

    def apply_mappings(self, df: pd.DataFrame, mappings: List[FieldMapping], defaults: Dict[str, Any]) -> pd.DataFrame:
        """Apply field mappings and defaults to transform the dataframe"""

        result_df = pd.DataFrame()

        # Apply mapped fields
        for mapping in mappings:
            if mapping.source_field in df.columns:
                result_df[mapping.target_field] = df[mapping.source_field]

                # Apply transformations if needed
                if mapping.transform_function:
                    result_df[mapping.target_field] = self._apply_transform(
                        result_df[mapping.target_field],
                        mapping.transform_function
                    )

        # Apply defaults for missing fields
        for field, default_value in defaults.items():
            if field not in result_df.columns:
                result_df[field] = default_value

        return result_df

    def _apply_transform(self, series: pd.Series, transform_name: str) -> pd.Series:
        """Apply transformation function to series"""

        if transform_name == 'normalize_payment_method':
            return series.str.lower().str.replace(' ', '_')
        elif transform_name == 'parse_date':
            return pd.to_datetime(series, errors='coerce')
        elif transform_name == 'clean_amount':
            # Remove currency symbols and convert to float
            return series.astype(str).str.replace(r'[^\d.]', '', regex=True).astype(float)
        elif transform_name == 'generate_receipt':
            # Generate receipt numbers if missing
            return series.fillna('').apply(lambda x: f"REC{datetime.now().strftime('%Y%m%d')}{hash(x) % 10000:04d}" if not x else x)

        return series

    def validate_mapped_data(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Validate the mapped data with detailed error reporting"""

        validation_results = {
            'valid_rows': 0,
            'invalid_rows': 0,
            'field_errors': {},
            'row_errors': [],
            'warnings': [],
            'suggestions': []
        }

        # Check required fields
        required_fields = [field for field, config in self.target_fields.items() if config['required']]
        missing_required = [field for field in required_fields if field not in df.columns]

        if missing_required:
            validation_results['field_errors']['missing_required'] = missing_required
            validation_results['suggestions'].extend([
                f"Missing required field '{field}': Consider mapping from available columns or setting a default value"
                for field in missing_required
            ])
            return validation_results

        # Validate each row
        for idx, row in df.iterrows():
            row_errors = []
            row_warnings = []

            # Validate student_id with more descriptive messages
            student_id = row.get('student_id')
            if pd.isna(student_id) or str(student_id).strip() == '':
                row_errors.append({
                    'field': 'student_id',
                    'error': 'Missing or empty student ID',
                    'suggestion': 'Ensure student ID is properly mapped from source data'
                })
            elif len(str(student_id).strip()) < 3:
                row_warnings.append({
                    'field': 'student_id',
                    'warning': f'Student ID "{student_id}" seems too short',
                    'suggestion': 'Verify student ID format is correct'
                })

            # Validate amount with enhanced checking
            amount = row.get('amount')
            try:
                amount_float = float(amount) if amount is not None else 0
                if amount_float <= 0:
                    row_errors.append({
                        'field': 'amount',
                        'error': f'Invalid amount: {amount} (must be greater than 0)',
                        'suggestion': 'Check if amount column contains valid numeric values'
                    })
                elif amount_float > 100000:  # Reasonable upper limit
                    row_warnings.append({
                        'field': 'amount',
                        'warning': f'Very large amount: {amount_float}',
                        'suggestion': 'Please verify this amount is correct'
                    })
            except (ValueError, TypeError):
                row_errors.append({
                    'field': 'amount',
                    'error': f'Invalid amount format: "{amount}" (expected numeric value)',
                    'suggestion': 'Amount should be a number (e.g., 1000, 1000.50)'
                })

            # Validate payment_date
            if 'payment_date' in df.columns:
                payment_date = row.get('payment_date')
                try:
                    parsed_date = pd.to_datetime(payment_date)
                    # Check if date is reasonable (not too far in past or future)
                    import datetime
                    current_year = datetime.datetime.now().year
                    if parsed_date.year < current_year - 2 or parsed_date.year > current_year + 1:
                        row_warnings.append({
                            'field': 'payment_date',
                            'warning': f'Payment date {parsed_date.date()} is outside expected range',
                            'suggestion': 'Verify the payment date is correct'
                        })
                except:
                    row_errors.append({
                        'field': 'payment_date',
                        'error': f'Invalid date format: "{payment_date}"',
                        'suggestion': 'Date should be in format YYYY-MM-DD, DD/MM/YYYY, or similar'
                    })

            # Check for student_name if available
            if 'student_name' in df.columns:
                student_name = row.get('student_name')
                if pd.isna(student_name) or str(student_name).strip() == '':
                    row_warnings.append({
                        'field': 'student_name',
                        'warning': 'Missing student name',
                        'suggestion': 'Student name helps with verification and record keeping'
                    })

            if row_errors:
                validation_results['invalid_rows'] += 1
                validation_results['row_errors'].append({
                    'row': idx + 1,
                    'errors': row_errors,
                    'warnings': row_warnings,
                    'data': {k: v for k, v in row.to_dict().items() if pd.notna(v)}
                })
            else:
                validation_results['valid_rows'] += 1
                if row_warnings:
                    validation_results['warnings'].extend([{
                        'row': idx + 1,
                        'warnings': row_warnings
                    }])

        # Add overall suggestions
        if validation_results['invalid_rows'] > 0:
            validation_results['suggestions'].append(
                f"Found {validation_results['invalid_rows']} invalid rows. "
                f"Review the error details above and correct the source data."
            )

        if validation_results['warnings']:
            validation_results['suggestions'].append(
                f"Found {len(validation_results['warnings'])} warnings. "
                f"Review warnings to ensure data quality."
            )

        return validation_results

    def create_mapping_suggestions(self, file_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Create intelligent mapping suggestions based on file analysis"""

        columns = file_analysis['columns']
        sample_data = file_analysis['sample_data']

        # Detect mappings
        mapping_result = self.detect_mappings(columns)

        # Analyze data patterns to improve suggestions
        enhanced_suggestions = {
            'automatic_mappings': [
                {
                    'source_field': m.source_field,
                    'target_field': m.target_field,
                    'confidence': m.confidence,
                    'sample_values': sample_data[0].get(m.source_field) if sample_data else None
                }
                for m in mapping_result.detected_mappings
            ],
            'missing_required_fields': mapping_result.missing_required_fields,
            'suggested_defaults': mapping_result.suggested_defaults,
            'confidence_score': mapping_result.confidence_score,
            'warnings': mapping_result.warnings,
            'recommendations': []
        }

        # Add contextual recommendations
        if 'Name' in columns and 'student_name' not in [m.target_field for m in mapping_result.detected_mappings]:
            enhanced_suggestions['recommendations'].append({
                'type': 'optional_mapping',
                'message': 'Consider mapping "Name" field to student_name for better record keeping'
            })

        if mapping_result.confidence_score < 0.7:
            enhanced_suggestions['recommendations'].append({
                'type': 'low_confidence',
                'message': 'Automatic mapping confidence is low. Please review and adjust mappings manually.'
            })

        return enhanced_suggestions

# Example usage and testing
def create_sample_mapping():
    """Create a sample mapping for testing"""

    mapper = SmartPaymentMapper()

    # Sample file columns from the user's Excel file
    sample_columns = ['SN', 'branch', 'Name', 'Grade', 'Reg', 'Quarter fee']

    # Detect mappings
    result = mapper.detect_mappings(sample_columns)

    return {
        'mappings': [
            {
                'source': m.source_field,
                'target': m.target_field,
                'confidence': m.confidence
            } for m in result.detected_mappings
        ],
        'missing_fields': result.missing_required_fields,
        'suggested_defaults': result.suggested_defaults,
        'confidence': result.confidence_score
    }

if __name__ == "__main__":
    # Test the mapper
    sample_result = create_sample_mapping()
    print("Sample Mapping Result:")
    print(f"Confidence: {sample_result['confidence']:.2f}")
    print(f"Mappings: {sample_result['mappings']}")
    print(f"Missing: {sample_result['missing_fields']}")
    print(f"Defaults: {sample_result['suggested_defaults']}")