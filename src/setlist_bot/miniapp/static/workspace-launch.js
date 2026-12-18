const identifier = "[0-9a-f]{32}";
const roleLink = new RegExp(`^team_(${identifier})$`);
const workspaceLink = new RegExp(
  `^ws_([a-z]+)_(${identifier})(?:_(${identifier}))?(?:_(${identifier}))?$`,
);
const setlistTargets = { variant: "variant", request: "decision", approved: "revision" };
const uuid = value => value.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");

export function workspaceLaunch(start = "") {
  const personal = {
    ws_home: { home: "1" },
    ws_profile: { view: "profile" },
    ws_gigs: { view: "my-gigs" },
    ws_calendar: { view: "my-gigs", section: "calendar" },
    ws_busy: { view: "my-gigs", section: "busy" },
    ws_help: { view: "help" },
    ws_inbox: { view: "inbox" },
  };
  if (Object.hasOwn(personal, start)) return personal[start];
  const legacy = roleLink.exec(start);
  if (legacy) return { band: legacy[1], view: "team", roles: "1" };
  const match = workspaceLink.exec(start);
  if (!match) return {};
  const [, section, band, performance, target] = match;
  if (!performance) {
    if (section === "invite") return { view: "personal-invitation", link: uuid(band) };
    if (section === "setup" || section === "joinchat") return { view: "onboarding", entry: uuid(band) };
    if (section === "join" || section === "band") return { view: "onboarding", join: uuid(band) };
    if (section === "team") return { band, view: "team" };
    if (section === "create") return { band, create: "1" };
    if (section === "addsongs") return { band, view: "repertoire" };
  }
  if (section === "song" && performance && !target)
    return { band, view: "repertoire", song: uuid(performance) };
  if (section === "catalog" && !performance) return { band, view: "repertoire" };
  if (section === "songs" && !target) {
    const proposal = performance ? uuid(performance) : null;
    return {
      band, view: "repertoire", proposals: "1",
      ...(proposal ? { proposal, focus: `catalog-${proposal}` } : {}),
    };
  }
  if (section === "event" && performance && !target) return { band, performance, view: "performance" };
  if (section === "timing" && performance && !target) return { band, performance, view: "timing" };
  if (target && Object.hasOwn(setlistTargets, section)) return {
    band, performance, view: "performance", [setlistTargets[section]]: uuid(target),
  };
  return {};
}
