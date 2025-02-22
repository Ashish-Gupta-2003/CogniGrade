document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Class code copy functionality
    const classCopyBtns = document.querySelectorAll('.copy-class-code');
    classCopyBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const codeElement = this.previousElementSibling;
            const code = codeElement.textContent;
            
            navigator.clipboard.writeText(code).then(() => {
                // Change button text temporarily
                const originalText = this.innerHTML;
                this.innerHTML = '<i class="bi bi-check"></i> Copied!';
                
                setTimeout(() => {
                    this.innerHTML = originalText;
                }, 2000);
            });
        });
    });
    
    // Enrollment invitation form validation
    const inviteForm = document.getElementById('invite-student-form');
    if (inviteForm) {
        inviteForm.addEventListener('submit', function(e) {
            e.preventDefault();
            const emailInput = this.querySelector('input[name="email"]');
            const email = emailInput.value.trim();
            
            if (!email || !validateEmail(email)) {
                const feedbackEl = this.querySelector('.invalid-feedback');
                emailInput.classList.add('is-invalid');
                feedbackEl.textContent = 'Please enter a valid email address';
                return;
            }
            
            const formData = new FormData(this);
            const classId = this.dataset.classId;
            
            fetch(`/invite-student?class_id=${classId}&email=${encodeURIComponent(email)}`, {
                method: 'POST',
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    showAlert('success', 'Invitation sent successfully!');
                    emailInput.value = '';
                } else {
                    showAlert('danger', data.message || 'Failed to send invitation');
                }
            })
            .catch(error => {
                showAlert('danger', 'An error occurred. Please try again.');
                console.error(error);
            });
        });
    }
    
    // Assignment form submission
    const assignmentForm = document.getElementById('assignmentForm');
    if (assignmentForm) {
        assignmentForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const dueDateInput = document.getElementById('due_date').value;
            const maxMarks = document.getElementById('max_marks').value;
            
            const formData = {
                title: document.getElementById('assignment_title').value,
                description: document.getElementById('assignment_description').value,
                due_date: dueDateInput ? new Date(dueDateInput).toISOString() : null,
                max_marks: maxMarks ? parseInt(maxMarks) : null
            };
            
            fetch(this.action, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(formData)
            })
            .then(response => {
                if (response.ok) {
                    window.location.reload();
                } else {
                    response.json().then(data => {
                        console.error('Error data:', data);
                        showAlert('danger', data.detail || 'Failed to create assignment');
                    });
                }
            })
            .catch(error => {
                showAlert('danger', 'An error occurred. Please try again.');
                console.error(error);
            });
        });
    }
    
    // File upload functions
    async function uploadQuestionPaper(assignmentId) {
        const fileInput = document.createElement('input');
        fileInput.type = 'file';
        fileInput.style.display = 'none';
        document.body.appendChild(fileInput);

        fileInput.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append('file', file);

            try {
                const response = await fetch(`/assignments/${assignmentId}/question-paper`, {
                    method: 'POST',
                    headers: {
                        'X-CSRF-Token': csrfToken
                    },
                    body: formData
                });

                if (!response.ok) {
                    throw new Error('Failed to upload question paper');
                }

                alert('Question paper uploaded successfully');
                location.reload();
            } catch (error) {
                console.error('Error uploading question paper:', error);
                alert('Failed to upload question paper');
            } finally {
                document.body.removeChild(fileInput);
            }
        });

        fileInput.click();
    }

    async function uploadMarkingScheme(assignmentId) {
        const fileInput = document.createElement('input');
        fileInput.type = 'file';
        fileInput.style.display = 'none';
        document.body.appendChild(fileInput);

        fileInput.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            const formData = new FormData();
            formData.append('file', file);

            try {
                const response = await fetch(`/assignments/${assignmentId}/marking-scheme`, {
                    method: 'POST',
                    headers: {
                        'X-CSRF-Token': csrfToken
                    },
                    body: formData
                });

                if (!response.ok) {
                    throw new Error('Failed to upload marking scheme');
                }

                alert('Marking scheme uploaded successfully');
                location.reload();
            } catch (error) {
                console.error('Error uploading marking scheme:', error);
                alert('Failed to upload marking scheme');
            } finally {
                document.body.removeChild(fileInput);
            }
        });

        fileInput.click();
    }

    // Email validation helper
    function validateEmail(email) {
        const re = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
        return re.test(email);
    }
    
    // Show alert helper
    function showAlert(type, message) {
        const alertsContainer = document.getElementById('alerts-container');
        if (!alertsContainer) return;
        
        const alert = document.createElement('div');
        alert.className = `alert alert-${type} alert-dismissible fade show`;
        alert.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
        `;
        
        alertsContainer.appendChild(alert);
        
        // Auto dismiss after 5 seconds
        setTimeout(() => {
            alert.classList.remove('show');
            setTimeout(() => {
                alert.remove();
            }, 150);
        }, 5000);
    }
});