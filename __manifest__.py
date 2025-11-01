{
    'name': 'Activation Code Manager',
    'version': '18.0.1.0.0',
    'category': 'Tools',
    'summary': 'Manage activation codes with serial numbers and customer verification',
    'description': """
        Activation Code Management System
        ==================================
        * Generate unique serial codes with fixed prefix
        * Create 16-digit alphanumeric activation codes
        * Bulk activation of serial codes
        * Website verification with customer data collection
        * Verification limit control (3 attempts)
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': ['base', 'website'],
    'data': [
        'security/ir.model.access.csv',
        'views/activation_code_views.xml',
        'views/activation_verification_views.xml',
        'views/website_verification_template.xml',
        'wizard/bulk_activate_wizard_views.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'activation_code_manager/static/src/js/verification.js',
            'activation_code_manager/static/src/css/verification.css',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
