/** @odoo-module **/

document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('activationForm');
    const submitBtn = document.getElementById('submitBtn');
    const resultDiv = document.getElementById('result-message');

    if (!form) return;

    // Format activation code input
    const activationInput = document.getElementById('activation_code');
    if (activationInput) {
        activationInput.addEventListener('input', function(e) {
            let value = e.target.value.replace(/[^A-Z0-9]/gi, '').toUpperCase();
            let formatted = '';
            for (let i = 0; i < value.length && i < 16; i++) {
                if (i > 0 && i % 4 === 0) {
                    formatted += '-';
                }
                formatted += value[i];
            }
            e.target.value = formatted;
        });
    }

    // Format serial code input
    const serialInput = document.getElementById('serial_code');
    if (serialInput) {
        serialInput.addEventListener('input', function(e) {
            let value = e.target.value.replace(/[^0-9]/g, '');
            e.target.value = value;
        });
    }

    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        // Disable submit button
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fa fa-spinner fa-spin me-2"></i>Verifying...';
        
        // Hide previous results
        resultDiv.style.display = 'none';
        
        // Get form data
        const formData = {
            serial_code: document.getElementById('serial_code').value.trim(),
            activation_code: document.getElementById('activation_code').value.trim(),
            customer_name: document.getElementById('customer_name').value.trim(),
            customer_email: document.getElementById('customer_email').value.trim(),
            customer_phone: document.getElementById('customer_phone').value.trim()
        };

        try {
            // Make API call
            const response = await fetch('/api/verify_activation', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    jsonrpc: '2.0',
                    method: 'call',
                    params: formData,
                    id: new Date().getTime()
                })
            });

            const data = await response.json();
            const result = data.result;

            // Display result
            displayResult(result);

        } catch (error) {
            displayResult({
                success: false,
                message: 'An error occurred while verifying. Please try again later.'
            });
        } finally {
            // Re-enable submit button
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fa fa-check-circle me-2"></i>Verify Activation Code';
        }
    });

    function displayResult(result) {
        resultDiv.style.display = 'block';
        
        if (result.success) {
            resultDiv.className = 'alert alert-success';
            resultDiv.innerHTML = `
                <h4 class="alert-heading">
                    <i class="fa fa-check-circle me-2"></i>Success!
                </h4>
                <p class="mb-2">${result.message}</p>
                <hr/>
                <p class="mb-1"><strong>Serial Code:</strong> ${result.serial_code}</p>
                <p class="mb-1"><strong>Verifications Used:</strong> ${result.verification_count} of 3</p>
                <p class="mb-0"><strong>Remaining Verifications:</strong> ${result.remaining_verifications}</p>
            `;
            
            // Clear form on success
            form.reset();
        } else {
            resultDiv.className = 'alert alert-danger';
            resultDiv.innerHTML = `
                <h4 class="alert-heading">
                    <i class="fa fa-exclamation-circle me-2"></i>Verification Failed
                </h4>
                <p class="mb-0">${result.message}</p>
            `;
        }

        // Scroll to result
        resultDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
});
