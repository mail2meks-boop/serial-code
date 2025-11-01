from odoo import http
from odoo.http import request
import logging

_logger = logging.getLogger(__name__)


class ActivationCodeController(http.Controller):

    @http.route('/activation/verify', type='http', auth='public', website=True, csrf=False)
    def verification_page(self, **kwargs):
        """Render the verification page"""
        return request.render('activation_code_manager.verification_page', {})

    @http.route('/api/verify_activation', type='json', auth='public', methods=['POST'], csrf=False, cors='*')
    def verify_activation(self, **kwargs):
        """API endpoint to verify activation code"""
        try:
            data = request.jsonrequest
            
            required_fields = ['activation_code', 'serial_code', 'customer_name', 'customer_email']
            missing_fields = [field for field in required_fields if not data.get(field)]
            
            if missing_fields:
                return {
                    'success': False,
                    'message': f'Missing required fields: {", ".join(missing_fields)}'
                }

            ip_address = request.httprequest.environ.get('HTTP_X_FORWARDED_FOR', 
                                                         request.httprequest.environ.get('REMOTE_ADDR', 'Unknown'))
            
            customer_data = {
                'name': data.get('customer_name'),
                'email': data.get('customer_email'),
                'phone': data.get('customer_phone', ''),
                'ip_address': ip_address.split(',')[0].strip() if ip_address else 'Unknown',
            }

            result = request.env['activation.code'].sudo().verify_code(
                activation_code=data.get('activation_code'),
                serial_code=data.get('serial_code'),
                customer_data=customer_data
            )

            return result

        except Exception as e:
            _logger.error(f"Error in verify_activation: {str(e)}")
            return {
                'success': False,
                'message': f'An error occurred: {str(e)}'
            }

    @http.route('/api/check_activation', type='json', auth='public', methods=['POST'], csrf=False, cors='*')
    def check_activation(self, **kwargs):
        """Check if an activation code exists and its status"""
        try:
            data = request.jsonrequest
            activation_code = data.get('activation_code')

            if not activation_code:
                return {'success': False, 'message': 'Activation code is required.'}

            code = request.env['activation.code'].sudo().search([
                ('activation_code', '=', activation_code)
            ], limit=1)

            if not code:
                return {'success': False, 'message': 'Activation code not found.'}

            return {
                'success': True,
                'data': {
                    'serial_code': code.serial_code,
                    'is_active': code.is_active,
                    'state': code.state,
                    'verification_count': code.verification_count,
                    'max_verification': code.max_verification,
                    'remaining_verifications': code.max_verification - code.verification_count
                }
            }

        except Exception as e:
            _logger.error(f"Error in check_activation: {str(e)}")
            return {'success': False, 'message': f'An error occurred: {str(e)}'}