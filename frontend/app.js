const uploadForm = document.getElementById('uploadForm');
const askForm = document.getElementById('askForm');
const fileInput = document.getElementById('fileInput');
const questionInput = document.getElementById('questionInput');
const uploadStatus = document.getElementById('uploadStatus');
const queryStatus = document.getElementById('queryStatus');
const chatMessages = document.getElementById('chatMessages');
const sourceList = document.getElementById('sourceList');
const clearChatBtn = document.getElementById('clearChatBtn');
const clearDocumentsBtn = document.getElementById('clearDocumentsBtn');
const SESSION_ID = crypto.randomUUID();

const API_URL = 'http://localhost:8000';

function setStatus(element, message, type = '') {
  element.textContent = message;
  element.className = `status ${type}`.trim();
}
function addMessage(text, sender) {
  const message = document.createElement('div');
  message.className = `chat-message ${sender}-message`;

  const label = document.createElement('strong');
  label.textContent = sender === 'user' ? 'You' : 'Smart RAG';

  const content = document.createElement('p');
  if (sender === 'assistant') {
  content.innerHTML = DOMPurify.sanitize(marked.parse(text));
} else {
  content.textContent = text;
}

  message.append(label, content);
  chatMessages.appendChild(message);

  chatMessages.scrollTop = chatMessages.scrollHeight;
}


function renderSources(sources, matches) {
  sourceList.replaceChildren();

  if (!sources || sources.length === 0) {
    const emptyItem = document.createElement('li');
    emptyItem.textContent = 'No document sources used (General AI mode).';
    sourceList.appendChild(emptyItem);
    return;
  }

  if (matches && matches.length > 0) {
    matches.forEach((match) => {
      const item = document.createElement('li');

      const title = document.createElement('strong');
      title.textContent = match.source;

      const score = document.createElement('p');
      score.textContent = `Similarity score: ${match.score}`;

      const passage = document.createElement('p');
      passage.textContent = match.text;

      item.append(title, score, passage);
      sourceList.appendChild(item);
    });
  } else {
    sources.forEach((source) => {
      const item = document.createElement('li');
      item.textContent = source;
      sourceList.appendChild(item);
    });
  }
}

uploadForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const files = Array.from(fileInput.files);

  if (!files.length) {
    setStatus(uploadStatus, 'Please choose at least one document.', 'error');
    return;
  }

  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));

  try {
    setStatus(uploadStatus, 'Uploading...', '');
    const response = await fetch(`${API_URL}/api/upload`, {
      method: 'POST',
      body: formData,
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || 'Upload failed');
    }

    setStatus(uploadStatus, `Uploaded: ${data.files.join(', ')}`, 'success');
    await loadIndexedDocuments();
  } catch (error) {
    setStatus(uploadStatus, error.message, 'error');
  }
});

askForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();

  if (!question) {
    setStatus(queryStatus, 'Please enter a question.', 'error');
    return;
  }

  try {
    setStatus(queryStatus, 'Searching the knowledge base...', '');
    const response = await fetch(`${API_URL}/api/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
  question,
  session_id: SESSION_ID,
}),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || 'Query failed');
    }
    addMessage(question, 'user');
addMessage(data.answer, 'assistant');

questionInput.value = '';

renderSources(data.sources, data.matches);
    setStatus(queryStatus, `Best match score: ${data.score}`, 'success');
  } catch (error) {
    setStatus(queryStatus, error.message, 'error');
    addMessage('No answer available.', 'assistant');
    renderSources([]);
  }
});

async function loadIndexedDocuments() {
  const documentsList = document.getElementById('documentsList');
  const documentsCount = document.getElementById('documentsCount');
  const documentsStatus = document.getElementById('documentsStatus');

  if (!documentsList || !documentsCount || !documentsStatus) return;

  documentsStatus.textContent = '';
  documentsList.replaceChildren();
  documentsCount.textContent = 'Loading documents...';

  try {
    const response = await fetch(`${API_URL}/api/documents`);

    if (!response.ok) {
      throw new Error(`Request failed: ${response.status}`);
    }

    const data = await response.json();

   documentsCount.textContent =
  `Total indexed documents: ${data.total_documents}`;

    if (!data.documents || data.documents.length === 0) {
      documentsStatus.textContent = 'No documents are currently indexed.';
      return;
    }

    
data.documents.forEach((doc) => {
  const item = document.createElement('li');
  item.textContent = `${doc.name} — ${doc.chunks} chunks`;
  documentsList.appendChild(item);
});

  } catch (error) {
    documentsCount.textContent = 'Unable to load documents.';
    documentsStatus.textContent =
      'Check that the Smart RAG backend is running.';
    console.error('Failed to load indexed documents:', error);
  }
}

document
  .getElementById('refreshDocumentsBtn')
  ?.addEventListener('click', loadIndexedDocuments);

document
  .getElementById('clearDocumentsBtn')
  ?.addEventListener('click', async () => {
    const confirmed = confirm(
      'Are you sure you want to clear the entire knowledge base?'
    );

    if (!confirmed) return;

    const documentsStatus = document.getElementById('documentsStatus');

    try {
      documentsStatus.textContent = 'Clearing knowledge base...';

      const response = await fetch(`${API_URL}/api/documents`, {
        method: 'DELETE',
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to clear knowledge base.');
      }

      documentsStatus.textContent = data.message;
      await loadIndexedDocuments();

    } catch (error) {
      documentsStatus.textContent = error.message;
      console.error('Failed to clear knowledge base:', error);
    }
  });
  clearChatBtn?.addEventListener('click', async () => {
  const confirmed = confirm(
    'Are you sure you want to clear this chat history?'
  );

  if (!confirmed) return;

  try {
    setStatus(queryStatus, 'Clearing chat...', '');

    const response = await fetch(`${API_URL}/api/chat/${SESSION_ID}`, {
      method: 'DELETE',
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || 'Failed to clear chat.');
    }

    chatMessages.replaceChildren();

const emptyMessage = document.createElement('div');
emptyMessage.className = 'chat-empty';
emptyMessage.textContent = 'Start a conversation with Smart RAG.';

chatMessages.appendChild(emptyMessage);

sourceList.replaceChildren();
questionInput.value = '';

    setStatus(queryStatus, data.message, 'success');

  } catch (error) {
    setStatus(queryStatus, error.message, 'error');
    console.error('Failed to clear chat:', error);
  }
});


document.addEventListener('DOMContentLoaded', loadIndexedDocuments);

