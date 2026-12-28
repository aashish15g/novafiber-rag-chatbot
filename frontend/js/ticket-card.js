import {element} from './common.js';

const statusLabels = {
  draft: 'Awaiting confirmation',
  open: 'Open',
  in_progress: 'In progress',
  resolved: 'Resolved'
};

export function ticketCard(ticket, {draft = false, admin = false} = {}) {
  const card = element('article', 'ticket-card');
  const heading = element('div', 'ticket-heading');
  heading.append(element('h3', '', ticket.subject),
    element('span', `ticket-status ${ticket.status}`, statusLabels[ticket.status] || ticket.status));
  card.append(heading, element('p', 'ticket-description', ticket.description));
  if (!draft) {
    card.append(element('p', 'ticket-reference', `Ticket ID: ${ticket.ticket_id}`),
      element('p', 'ticket-reference', `Last updated: ${new Date(ticket.updated_at).toLocaleString()}`));
  }
  if (admin) card.append(element('p', 'ticket-reference', `Customer ID: ${ticket.user_id}`));
  return card;
}
