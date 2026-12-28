import {api, element, mountShell, renderAnswer, sourceCard, watchReadiness} from './common.js';
import {ticketCard} from './ticket-card.js';

mountShell();

const form = document.getElementById('chat-form');
const input = document.getElementById('question');
const button = document.getElementById('send');
const messages = document.getElementById('messages');
let ready = false;
let busy = false;
const history = [];

function remember(role, text) {
  history.push({role, text: text.slice(0, 2000)});
  if (history.length > 12) history.shift();
}

function renderDraft(container, ticket) {
  const card = ticketCard(ticket, {draft: true});
  const actions = element('div', 'ticket-actions');
  const confirm = element('button', 'primary', 'Submit ticket');
  const cancel = element('button', 'secondary', 'Cancel draft');
  confirm.type = cancel.type = 'button';
  const notice = element('p', 'ticket-feedback');
  notice.setAttribute('role', 'status');
  actions.append(confirm, cancel);
  card.append(actions, notice);
  container.append(card);

  async function handle(submit) {
    confirm.disabled = cancel.disabled = true;
    notice.textContent = submit ? 'Submitting your ticket…' : 'Canceling the draft…';
    try {
      if (submit) {
        const result = await api(`/api/tickets/${ticket.ticket_id}/confirm`, {method: 'POST'});
        const message = `Ticket submitted. Reference: ${result.ticket_id}`;
        const submitted = ticketCard(result);
        const link = element('a', 'secondary', 'Track my tickets');
        link.href = '/tickets';
        submitted.append(element('p', 'ticket-feedback', message), link);
        card.replaceWith(submitted);
        remember('assistant', message);
      } else {
        await api(`/api/tickets/${ticket.ticket_id}/draft`, {method: 'DELETE'});
        card.replaceChildren(element('p', 'ticket-feedback', 'Draft canceled. No ticket was opened.'));
        remember('assistant', 'The support ticket draft was canceled.');
      }
    } catch (error) {
      notice.textContent = error.message;
      confirm.disabled = cancel.disabled = false;
    }
  }
  confirm.addEventListener('click', () => handle(true));
  cancel.addEventListener('click', () => handle(false));
}

watchReadiness(state => {
  ready = state.ready && state.generation_configured;
  button.disabled = busy || !ready;
});

document.querySelectorAll('[data-question]').forEach(button => button.addEventListener('click', () => {
  input.value = button.dataset.question;
  input.focus();
  input.scrollIntoView({block: 'center'});
}));

input.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!busy && ready) form.requestSubmit();
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  const question = input.value.trim();
  if (!question || busy || !ready) return;
  busy = true;
  form.setAttribute('aria-busy', 'true');
  button.disabled = true;
  document.getElementById('welcome')?.remove();
  messages.append(element('div', 'message question', question));
  input.value = '';
  const answer = element('div', 'message answer');
  answer.append(element('div', 'answer-label', 'NOVAFIBER · NOVA'), element('div', 'answer-copy', 'Reviewing your request…'));
  messages.append(answer);
  answer.scrollIntoView({block: 'nearest'});
  try {
    const result = await api('/api/support/chat', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({question, history})});
    remember('user', question);
    remember('assistant', result.answer);
    renderAnswer(answer.querySelector('.answer-copy'), result.answer);
    if (result.ticket_draft) renderDraft(answer, result.ticket_draft);
    if (result.tickets.length) {
      const list = element('div', 'ticket-list');
      result.tickets.forEach(ticket => list.append(ticketCard(ticket)));
      answer.append(list);
    }
    if (result.sources.length) {
      const sources = element('div', 'sources');
      result.sources.forEach(source => sources.append(sourceCard(source)));
      answer.append(sources);
    }
  } catch (error) {
    answer.querySelector('.answer-copy').textContent = error instanceof TypeError
      ? 'We couldn’t reach Nova. Check your connection and try again.' : error.message;
    answer.classList.add('error-text');
    const retry = element('button', 'secondary', 'Retry this question');
    retry.type = 'button';
    retry.addEventListener('click', () => { input.value = question; form.requestSubmit(); });
    answer.append(retry);
  } finally {
    busy = false;
    form.setAttribute('aria-busy', 'false');
    button.disabled = !ready;
    input.focus();
  }
});
