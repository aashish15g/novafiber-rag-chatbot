import {api, element, mountShell} from './common.js';
import {ticketCard} from './ticket-card.js';

const admin = location.pathname === '/admin/tickets';
mountShell({admin, tickets: true});
const list = document.getElementById('ticket-list');
const notice = document.getElementById('ticket-notice');
const refresh = document.getElementById('refresh-tickets');

if (admin) {
  document.getElementById('tickets-title').textContent = 'Customer support tickets';
  document.getElementById('tickets-description').textContent = 'Review submitted requests and update their status.';
  document.getElementById('new-ticket').hidden = true;
}

function addStatusEditor(card, ticket) {
  const actions = element('div', 'ticket-actions');
  const label = element('label', 'ticket-reference', 'Update status');
  const select = element('select', 'ticket-select');
  label.htmlFor = select.id = `status-${ticket.ticket_id}`;
  [['open', 'Open'], ['in_progress', 'In progress'], ['resolved', 'Resolved']].forEach(([value, text]) => {
    const option = element('option', '', text);
    option.value = value;
    select.append(option);
  });
  select.value = ticket.status;
  const save = element('button', 'primary', 'Save status');
  save.type = 'button';
  const feedback = element('p', 'ticket-feedback');
  feedback.setAttribute('role', 'status');
  actions.append(label, select, save);
  card.append(actions, feedback);
  save.addEventListener('click', async () => {
    select.disabled = save.disabled = true;
    feedback.textContent = 'Saving…';
    try {
      const updated = await api(`/api/tickets/${ticket.ticket_id}/status`, {
        method: 'PATCH', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({status: select.value})
      });
      const nextCard = ticketCard(updated, {admin: true});
      addStatusEditor(nextCard, updated);
      nextCard.append(element('p', 'ticket-feedback', 'Status saved.'));
      card.replaceWith(nextCard);
    } catch (error) {
      feedback.textContent = error.message;
      select.disabled = save.disabled = false;
    }
  });
}

async function loadTickets() {
  refresh.disabled = true;
  notice.hidden = false;
  notice.textContent = 'Loading tickets…';
  try {
    const tickets = await api(admin ? '/api/tickets/admin' : '/api/tickets');
    list.replaceChildren();
    document.getElementById('ticket-count').textContent = `${tickets.length} submitted ${tickets.length === 1 ? 'ticket' : 'tickets'}`;
    notice.hidden = tickets.length > 0;
    notice.textContent = admin ? 'No customers have submitted tickets yet.' : 'No submitted tickets yet. Ask Nova if you need more help.';
    tickets.forEach(ticket => {
      const card = ticketCard(ticket, {admin});
      if (admin) addStatusEditor(card, ticket);
      list.append(card);
    });
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    refresh.disabled = false;
  }
}

refresh.addEventListener('click', loadTickets);
loadTickets();
