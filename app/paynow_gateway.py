from urllib.parse import parse_qs, urlparse

from paynow import Paynow


def create_mobile_prompt(client, transaction_id, label, amount, phone_number):
	paynow = Paynow(
		client["paynow_integration_id"],
		client["paynow_integration_key"],
		client["paynow_return_url"],
		client["paynow_result_url"],
	)
	payment = paynow.create_payment(transaction_id, client["paynow_email"])
	payment.add(label, float(amount))
	response = paynow.send_mobile(payment, phone_number, "ecocash")

	if not response.success:
		raise RuntimeError(f"Paynow failed: {response.data}")

	guid = None
	if response.poll_url:
		parsed = urlparse(response.poll_url)
		guid = parse_qs(parsed.query).get("guid", [None])[0]

	return response.poll_url, guid, response.data
