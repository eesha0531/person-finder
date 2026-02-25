// static/script.js
document.getElementById('searchForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const company = document.getElementById('company').value;
    const designation = document.getElementById('designation').value;
    
    try {
        const response = await fetch('/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ company, designation })
        });
        const data = await response.json();
        
        const resultDiv = document.getElementById('result');
        if (data.error) {
            resultDiv.innerHTML = `<p>Error: ${data.error}</p>`;
        } else if (data.confidence_score === 0) {
            resultDiv.innerHTML = '<p>No results found.</p>';
        } else {
            resultDiv.innerHTML = `
                <p><strong>First Name:</strong> ${data.first_name}</p>
                <p><strong>Last Name:</strong> ${data.last_name}</p>
                <p><strong>Current Title:</strong> ${data.current_title}</p>
                <p><strong>Source URL:</strong> <a href="${data.source_url}" target="_blank">${data.source_url}</a></p>
                <p><strong>Confidence Score:</strong> ${data.confidence_score}%</p>
            `;
        }
    } catch (error) {
        console.error(error);
        document.getElementById('result').innerHTML = '<p>An error occurred. Please try again.</p>';
    }
});