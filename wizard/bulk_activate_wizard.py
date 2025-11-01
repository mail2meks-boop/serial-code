from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class BulkActivateWizard(models.TransientModel):
    _name = 'bulk.activate.wizard'
    _description = 'Bulk Activate Wizard'

    operation_type = fields.Selection([
        ('generate', 'Generate New Codes'),
        ('activate', 'Activate Existing Codes'),
        ('generate_activate', 'Generate & Activate')
    ], string='Operation Type', required=True, default='generate_activate')
    
    count = fields.Integer(string='Number of Codes to Generate', default=5000)
    start_id = fields.Integer(string='Start Serial Number', default=1)
    end_id = fields.Integer(string='End Serial Number', default=5000)
    total_count = fields.Integer(string='Total Records', compute='_compute_total_count')
    
    show_count = fields.Boolean(compute='_compute_show_fields')
    show_range = fields.Boolean(compute='_compute_show_fields')

    @api.depends('operation_type')
    def _compute_show_fields(self):
        for wizard in self:
            wizard.show_count = wizard.operation_type in ['generate', 'generate_activate']
            wizard.show_range = wizard.operation_type == 'activate'

    @api.depends('start_id', 'end_id', 'count', 'operation_type')
    def _compute_total_count(self):
        for wizard in self:
            if wizard.operation_type == 'activate':
                if wizard.start_id and wizard.end_id and wizard.end_id >= wizard.start_id:
                    wizard.total_count = wizard.end_id - wizard.start_id + 1
                else:
                    wizard.total_count = 0
            else:
                wizard.total_count = wizard.count

    @api.constrains('start_id', 'end_id', 'count')
    def _check_values(self):
        for wizard in self:
            if wizard.operation_type == 'activate':
                if wizard.start_id < 1:
                    raise ValidationError(_('Start Serial Number must be greater than 0.'))
                if wizard.end_id < wizard.start_id:
                    raise ValidationError(_('End Serial Number must be greater than or equal to Start Serial Number.'))
                if wizard.total_count > 50000:
                    raise ValidationError(_('Cannot process more than 50,000 records at once.'))
            else:
                if wizard.count < 1:
                    raise ValidationError(_('Number of codes must be greater than 0.'))
                if wizard.count > 50000:
                    raise ValidationError(_('Cannot generate more than 50,000 codes at once.'))

    def action_execute(self):
        """Execute the selected operation"""
        self.ensure_one()
        
        if self.operation_type == 'generate':
            return self._action_generate()
        elif self.operation_type == 'activate':
            return self._action_activate_existing()
        elif self.operation_type == 'generate_activate':
            return self._action_generate_and_activate()

    def _action_generate(self):
        """Generate new codes without activating"""
        self.ensure_one()
        
        try:
            created_codes = self.env['activation.code'].bulk_generate(
                count=self.count,
                activate=False
            )
            
            message = _('%d activation codes have been generated successfully in draft state.') % len(created_codes)
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': message,
                    'type': 'success',
                    'sticky': False,
                }
            }
        except Exception as e:
            raise ValidationError(_('Error generating codes: %s') % str(e))

    def _action_activate_existing(self):
        """Activate codes in the specified range"""
        self.ensure_one()
        
        codes = self.env['activation.code'].search([
            ('serial_number', '>=', self.start_id),
            ('serial_number', '<=', self.end_id),
            ('state', 'in', ['draft'])
        ])

        if not codes:
            raise ValidationError(_('No draft codes found in the specified range (Serial: %d to %d).') % (self.start_id, self.end_id))

        activated_count = 0
        for code in codes:
            try:
                code.action_activate()
                activated_count += 1
            except Exception as e:
                continue

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('%d activation codes have been activated successfully.') % activated_count,
                'type': 'success',
                'sticky': False,
            }
        }

    def _action_generate_and_activate(self):
        """Generate new codes and activate them immediately"""
        self.ensure_one()
        
        try:
            created_codes = self.env['activation.code'].bulk_generate(
                count=self.count,
                activate=True
            )
            
            message = _('%d activation codes have been generated and activated successfully.') % len(created_codes)
            first_serial = created_codes[0].serial_number if created_codes else 0
            last_serial = created_codes[-1].serial_number if created_codes else 0
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': _('%s\nSerial Range: %d to %d') % (message, first_serial, last_serial),
                    'type': 'success',
                    'sticky': True,
                }
            }
        except Exception as e:
            raise ValidationError(_('Error generating and activating codes: %s') % str(e))


class BulkGenerateWizard(models.TransientModel):
    _name = 'bulk.generate.wizard'
    _description = 'Bulk Generate Codes Wizard'

    count = fields.Integer(string='Number of Codes', required=True, default=5000)
    start_serial = fields.Integer(string='Starting Serial Number')
    auto_activate = fields.Boolean(string='Activate Immediately', default=True)
    next_serial = fields.Integer(string="Next Serial")
    
    @api.constrains('count')
    def _check_count(self):
        for wizard in self:
            if wizard.count < 1:
                raise ValidationError(_('Number of codes must be at least 1.'))
            if wizard.count > 50000:
                raise ValidationError(_('Cannot generate more than 50,000 codes at once.'))
    
    @api.constrains('start_serial')
    def _check_start_serial(self):
        for wizard in self:
            if wizard.start_serial and wizard.start_serial < 1:
                raise ValidationError(_('Starting serial number must be greater than 0.'))

    def action_generate(self):
        """Generate activation codes in bulk"""
        self.ensure_one()
        
        try:
            if self.start_serial:
                existing = self.env['activation.code'].search([
                    ('serial_number', '>=', self.start_serial),
                    ('serial_number', '<', self.start_serial + self.count)
                ], limit=1)
                
                if existing:
                    raise ValidationError(_(
                        'Serial numbers starting from %d already exist. '
                        'Please choose a different starting number or leave it empty for auto-generation.'
                    ) % self.start_serial)
            
            created_codes = self.env['activation.code'].bulk_generate(
                count=self.count,
                start_serial=self.start_serial,
                activate=self.auto_activate
            )
            
            first_serial = created_codes[0].serial_number
            last_serial = created_codes[-1].serial_number
            
            state_text = "activated" if self.auto_activate else "created in draft state"
            message = _(
                '%d activation codes have been %s.\n\n'
                'Serial Range: %d to %d\n'
                'First Code: %s\n'
                'Last Code: %s'
            ) % (
                len(created_codes),
                state_text,
                first_serial,
                last_serial,
                created_codes[0].activation_code,
                created_codes[-1].activation_code
            )
            
            return {
                'name': _('Generated Activation Codes'),
                'type': 'ir.actions.act_window',
                'res_model': 'activation.code',
                'view_mode': 'tree,form',
                'domain': [('id', 'in', created_codes.ids)],
                'context': {'default_message': message},
                'target': 'current',
            }
            
        except Exception as e:
            raise ValidationError(_('Failed to generate codes: %s') % str(e))