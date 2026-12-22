// Live feedback on new passwords. The server enforces the real rules.
const password = document.getElementById("password");
const confirmation = document.getElementById("confirm_password");
const meter = document.getElementById("strength");
const match = document.getElementById("match");

function update() {
  const value = password.value;
  if (meter) {
    meter.value = [value.length >= 10, value.length >= 14, /[a-z]/i.test(value) && /\d/.test(value), /[^a-z0-9]/i.test(value)]
      .filter(Boolean).length;
  }
  if (match && confirmation) {
    match.textContent = !confirmation.value ? "" : confirmation.value === value ? "Passwords match." : "Passwords do not match yet.";
  }
}

if (password && confirmation) {
  password.addEventListener("input", update);
  confirmation.addEventListener("input", update);
}
