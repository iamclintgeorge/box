frappe.provide("frappe_box");

const LEVELS = {
	ok: { label: __("Healthy"), theme: "green" },
	warning: { label: __("Needs attention"), theme: "amber" },
	critical: { label: __("Problem"), theme: "red" },
};

frappe_box.StorageSection = class StorageSection {
	constructor($section, ui) {
		this.$section = $section;
		this.ui = ui;
	}

	async load() {
		const { section, skeleton_rows, retry_html, call } = this.ui;
		this.$section.html(section(__("Storage"), skeleton_rows(2)));
		try {
			this.show(await call("frappe_box_app.api.storage_overview", {}, { silent: true }));
		} catch (error) {
			this.$section.html(section(__("Storage"), retry_html(__("Couldn't reach the box's storage service."))));
			this.$section.find(".fb-retry").on("click", () => this.load());
		}
	}

	show(overview) {
		const rows = [this.health_row(overview.health), ...overview.health.problems.map((p) => this.problem_row(p))];
		rows.push(...overview.disks.filter((d) => d.role !== "ignored").map((d) => this.disk_row(d)));
		rows.push(this.email_row(overview));
		this.$section.html(this.ui.section(__("Storage"), rows.join("")));
		this.$section.find(".fb-switch:not([disabled])").on("click", () => this.toggle_email(!overview.email_alerts));
	}

	health_row(health) {
		const level = LEVELS[health.level] || LEVELS.warning;
		const checked = new Date(health.checked_at * 1000).toLocaleString();
		return this.ui.row(__("Health"), this.ui.badge_html(level.label, level.theme), __("Checked {0}", [checked]));
	}

	problem_row(problem) {
		const level = LEVELS[problem.level] || LEVELS.warning;
		return this.ui.row(this.ui.esc(problem.message), this.ui.badge_html(level.label, level.theme));
	}

	disk_row(disk) {
		const role = disk.role === "boot" ? __("System disk") : __("Not in use");
		const details = [format_size(disk.size), disk.media.toUpperCase(), disk.transport.toUpperCase()].filter(Boolean);
		return this.ui.row(
			this.ui.esc(disk.model || disk.path),
			this.ui.badge_html(role, disk.role === "boot" ? "green" : ""),
			this.ui.esc(details.join(" · "))
		);
	}

	email_row(overview) {
		const disabled = !overview.email_ready && !overview.email_alerts;
		const toggle = `<button class="fb-switch" role="switch" aria-checked="${
			overview.email_alerts ? "true" : "false"
		}" aria-label="${__("Email storage alerts")}"${disabled ? " disabled" : ""}></button>`;
		const hint = disabled
			? __("Set up an outgoing Email Account to turn this on.")
			: __("Critical problems, such as a failing disk, are also emailed to System Managers.");
		return this.ui.row(__("Email storage alerts"), toggle, hint);
	}

	async toggle_email(enabled) {
		await this.ui.call("frappe_box_app.api.set_storage_email_alerts", { enabled });
		this.load();
	}
};

function format_size(bytes) {
	const units = ["B", "KB", "MB", "GB", "TB"];
	let size = bytes;
	let unit = 0;
	while (size >= 1000 && unit < units.length - 1) {
		size /= 1000;
		unit += 1;
	}
	return `${size >= 100 ? Math.round(size) : size.toFixed(1)} ${units[unit]}`;
}
