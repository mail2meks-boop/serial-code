from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import random
import string
import logging

_logger = logging.getLogger(__name__)


class ActivationCode(models.Model):
    _name = 'activation.code'
    _description = 'Activation Code'
    _order = 'serial_number desc'
    _rec_name = 'serial_code'

    PREFIX = '20020011'
    ACTIVATION_LENGTH = 16

    serial_number = fields.Integer(string='Serial Number', required=True, readonly=True, copy=False)
    serial_code = fields.Char(string='Serial Code', compute='_compute_serial_code', store=True, index=True)
    activation_code = fields.Char(string='Activation Code', size=16, readonly=True, copy=False, index=True)
    is_active = fields.Boolean(string='Is Active', default=False, tracking=True)
    activation_date = fields.Datetime(string='Activation Date', readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('verified', 'Verified'),
        ('blocked', 'Blocked')
    ], string='Status', default='draft', tracking=True)
    verification_count = fields.Integer(string='Verification Count', default=0, readonly=True)
    max_verification = fields.Integer(string='Max Verifications', default=3)
    verification_ids = fields.One2many('activation.verification', 'activation_code_id', string='Verifications')
    notes = fields.Text(string='Notes')
    active = fields.Boolean(string='Active', default=True)

    _sql_constraints = [
        ('serial_number_unique', 'UNIQUE(serial_number)', 'Serial number must be unique!'),
        ('activation_code_unique', 'UNIQUE(activation_code)', 'Activation code must be unique!'),
    ]

    @api.depends('serial_number')
    def _compute_serial_code(self):
        for record in self:
            if record.serial_number:
                record.serial_code = f"{self.PREFIX}{record.serial_number:08d}"
            else:
                record.serial_code = False

    @api.model
    def _generate_activation_code(self):
        """Generate a unique 16-digit alphanumeric activation code"""
        while True:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=self.ACTIVATION_LENGTH))
            formatted_code = '-'.join([code[i:i+4] for i in range(0, len(code), 4)])
            if not self.search([('activation_code', '=', formatted_code)], limit=1):
                return formatted_code

    @api.model
    def _generate_bulk_activation_codes(self, count, existing_codes=None):
        """
        Generate multiple unique activation codes in bulk efficiently
        Args:
            count: Number of codes to generate
            existing_codes: Set of existing activation codes to avoid duplicates
        Returns:
            List of unique activation codes
        """
        if existing_codes is None:
            existing_codes = set()
        
        generated_codes = []
        max_attempts = count * 10
        attempts = 0
        
        while len(generated_codes) < count and attempts < max_attempts:
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=self.ACTIVATION_LENGTH))
            formatted_code = '-'.join([code[i:i+4] for i in range(0, len(code), 4)])
            
            if formatted_code not in existing_codes and formatted_code not in generated_codes:
                generated_codes.append(formatted_code)
            
            attempts += 1
        
        if len(generated_codes) < count:
            raise UserError(_('Unable to generate enough unique activation codes. Please try again.'))
        
        return generated_codes

    @api.model
    def create(self, vals):
        """Override create to auto-generate activation code and serial number"""
        if not vals.get('activation_code'):
            vals['activation_code'] = self._generate_activation_code()
        
        if not vals.get('serial_number'):
            last_record = self.search([], order='serial_number desc', limit=1)
            vals['serial_number'] = (last_record.serial_number + 1) if last_record else 1
        
        return super(ActivationCode, self).create(vals)

    def action_activate(self):
        """Activate the code"""
        for record in self:
            if record.state == 'blocked':
                raise UserError(_('Cannot activate a blocked code.'))
            record.write({
                'is_active': True,
                'state': 'active',
                'activation_date': fields.Datetime.now()
            })
        return True

    def action_deactivate(self):
        """Deactivate the code"""
        for record in self:
            record.write({
                'is_active': False,
                'state': 'draft'
            })
        return True

    def action_block(self):
        """Block the code"""
        for record in self:
            record.write({
                'state': 'blocked',
                'is_active': False
            })
        return True

    @api.model
    def bulk_generate(self, count, start_serial=None, activate=False):
        """
        Efficiently generate activation codes in bulk
        Args:
            count: Number of codes to generate
            start_serial: Starting serial number (optional)
            activate: Whether to activate codes immediately
        Returns:
            Created activation code records
        """
        _logger.info(f"Starting bulk generation of {count} activation codes")
        
        if count <= 0:
            raise ValidationError(_('Count must be greater than 0'))
        if count > 50000:
            raise ValidationError(_('Cannot generate more than 50,000 codes at once. Please use smaller batches.'))
        
        # Determine starting serial number
        if start_serial:
            # Check if user-specified start_serial already exists
            existing_check = self.search([('serial_number', '=', start_serial)], limit=1)
            if existing_check:
                raise ValidationError(_(
                    'Serial number %d already exists. '
                    'Please choose a different starting number or leave it empty for auto-generation.'
                ) % start_serial)
            last_serial = start_serial - 1
        else:
            # Auto-generate: find the highest existing serial number
            last_record = self.search([], order='serial_number desc', limit=1)
            last_serial = last_record.serial_number if last_record else 0
        
        # Check for any existing serials in the target range
        max_serial = last_serial + count
        existing_serials = self.search([
            ('serial_number', '>', last_serial),
            ('serial_number', '<=', max_serial)
        ]).mapped('serial_number')
        
        if existing_serials:
            raise ValidationError(_(
                'Serial numbers already exist in the range %d to %d. '
                'Existing serials: %s. Please choose a different starting serial number.'
            ) % (last_serial + 1, max_serial, str(sorted(existing_serials)[:10])))
        
        _logger.info("Fetching existing activation codes...")
        existing_codes = set(self.search([]).mapped('activation_code'))
        _logger.info(f"Found {len(existing_codes)} existing activation codes")
        
        _logger.info(f"Generating {count} unique activation codes...")
        activation_codes = self._generate_bulk_activation_codes(count, existing_codes)
        _logger.info(f"Successfully generated {len(activation_codes)} unique codes")
        
        _logger.info("Preparing bulk insert data...")
        create_vals = []
        current_time = fields.Datetime.now() if activate else False
        
        for i in range(count):
            serial_num = last_serial + i + 1
            vals = {
                'serial_number': serial_num,
                'activation_code': activation_codes[i],
            }
            
            if activate:
                vals.update({
                    'is_active': True,
                    'state': 'active',
                    'activation_date': current_time
                })
            
            create_vals.append(vals)
        
        _logger.info("Starting bulk insert...")
        batch_size = 1000
        created_records = self.env['activation.code']
        
        for i in range(0, len(create_vals), batch_size):
            batch = create_vals[i:i + batch_size]
            _logger.info(f"Inserting batch {i//batch_size + 1}/{(len(create_vals)-1)//batch_size + 1} ({len(batch)} records)...")
            created_records |= self.create(batch)
        
        _logger.info(f"Successfully created {len(created_records)} activation codes")
        return created_records

    @api.model
    def verify_code(self, activation_code, serial_code, customer_data):
        """Verify activation code from website"""
        code = self.search([('activation_code', '=', activation_code)], limit=1)

        if not code:
            return {'success': False, 'message': _('Invalid activation code.')}

        if code.serial_code != serial_code:
            return {'success': False, 'message': _('Serial code does not match the activation code.')}

        if not code.is_active or code.state != 'active':
            return {'success': False, 'message': _('This activation code is not active. Please contact support.')}

        if code.state == 'blocked':
            return {'success': False, 'message': _('This code has been blocked due to too many verification attempts. Please contact support.')}

        if code.verification_count >= code.max_verification:
            code.state = 'blocked'
            return {'success': False, 'message': _('Verification limit exceeded. Please contact support.')}

        self.env['activation.verification'].create({
            'activation_code_id': code.id,
            'customer_name': customer_data.get('name'),
            'customer_email': customer_data.get('email'),
            'customer_phone': customer_data.get('phone'),
            'verification_date': fields.Datetime.now(),
            'ip_address': customer_data.get('ip_address'),
        })

        code.verification_count += 1
        
        if code.verification_count == 1:
            code.state = 'verified'

        remaining = code.max_verification - code.verification_count

        return {
            'success': True,
            'message': _('Activation code verified successfully!'),
            'serial_code': code.serial_code,
            'remaining_verifications': remaining,
            'verification_count': code.verification_count
        }


class ActivationVerification(models.Model):
    _name = 'activation.verification'
    _description = 'Activation Verification Record'
    _order = 'verification_date desc'

    activation_code_id = fields.Many2one('activation.code', string='Activation Code', required=True, ondelete='cascade')
    serial_code = fields.Char(related='activation_code_id.serial_code', string='Serial Code', store=True)
    activation_code = fields.Char(related='activation_code_id.activation_code', string='Activation Code', store=True)
    customer_name = fields.Char(string='Customer Name', required=True)
    customer_email = fields.Char(string='Customer Email', required=True)
    customer_phone = fields.Char(string='Customer Phone')
    verification_date = fields.Datetime(string='Verification Date', required=True, default=fields.Datetime.now)
    ip_address = fields.Char(string='IP Address')
    user_agent = fields.Char(string='User Agent')
    notes = fields.Text(string='Notes')