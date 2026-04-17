// static/js/main.js
document.addEventListener('DOMContentLoaded', () => {
    const tabs = document.querySelectorAll('.tab');
    const tabContents = document.querySelectorAll('.tab-content');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            // Remove active class from all tabs
            tabs.forEach(t => t.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));

            // Add active class to clicked tab
            tab.classList.add('active');
            
            // Show corresponding content
            const target = tab.getAttribute('data-target');
            document.getElementById(`${target}-form`).classList.add('active');
            
            // Sync select values
            const val = document.querySelector(`#${target === 'single' ? 'bulk' : 'single'}-form select[name="template_id"]`).value;
            document.querySelector(`#${target}-form select[name="template_id"]`).value = val;
        });
    });

    // Handle preview error
    const previewImg = document.getElementById('preview-image');
    if (previewImg) {
        previewImg.addEventListener('error', function() {
            this.style.display = 'none';
            document.getElementById('preview-fallback').style.display = 'block';
        });
        previewImg.addEventListener('load', function() {
            this.style.display = 'block';
            const fallback = document.getElementById('preview-fallback');
            if(fallback) fallback.style.display = 'none';
        });
    }
});

function updatePreview(templateId) {
    const img = document.getElementById('preview-image');
    if (img) {
        // Add a timestamp to bypass browser cache if needed
        img.src = `/preview/${templateId}?t=${new Date().getTime()}`;
    }
}
