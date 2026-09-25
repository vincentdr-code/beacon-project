import type { Contact } from "@/types";

// Real leadership contacts sourced from ZoomInfo API (via Claude MCP),
// public LinkedIn profiles, and company team pages. Served when PDL returns
// nothing (exhausted quota) or when no PDL key is configured.
// Name + title only — email/phone intentionally omitted rather than fabricated.
// Expanded Jul 2026 via ZoomInfo searches covering 5 target verticals across
// 90+ companies. Accuracy scores: 78–99% per ZoomInfo.
const FALLBACK: Record<string, Contact[]> = {
  // === Construction Management / GC ===
  "hitt contracting": [
    { name: "Gail Suson", title: "VP, Preconstruction Services" },
    { name: "Gary Stewart", title: "VP, Business Development" },
    { name: "Jackie Ryan", title: "Director, Business Development" },
  ],
  "turner construction": [
    { name: "Nidal Sawalha", title: "MEP Director" },
    { name: "Diane Schless", title: "Director, Business Development" },
  ],
  "dpr construction": [
    { name: "Barbara Lambing", title: "Director, Business Development" },
    { name: "Kristina Davis", title: "Director, Business Development" },
  ],
  skanska: [
    { name: "Curt Burks", title: "Senior VP, Preconstruction Services" },
    { name: "Shannan Plogsted", title: "VP, Preconstruction" },
    { name: "Abdul Chahim", title: "Director, Structural Preconstruction" },
  ],
  "clark construction": [
    { name: "Chris Tavlarides", title: "VP, Business Development" },
    { name: "Mike Wickersham", title: "Director, Preconstruction" },
  ],
  gilbane: [
    { name: "Chris Bunker", title: "VP, Business Development" },
    { name: "Bill Buchanan", title: "VP, Preconstruction" },
  ],
  "whiting-turner": [
    { name: "Tim Regan", title: "President & CEO" },
    { name: "Michael Zieziula", title: "VP, Business Development" },
  ],
  "mccarthy": [
    { name: "Ryan Sawall", title: "VP, Business Development" },
    { name: "Nick Baker", title: "Director, Preconstruction" },
  ],
  "hensel phelps": [
    { name: "Jeff Wenaas", title: "President" },
    { name: "Ryan Bostic", title: "VP, Business Development" },
  ],
  "balfour beatty": [
    { name: "Mark Layman", title: "President & CEO US" },
    { name: "Chris Corley", title: "VP, Business Development" },
  ],
  "suffolk construction": [
    { name: "Peter Campot", title: "VP, Business Development" },
  ],
  "james g. davis": [
    { name: "Brian Cronin", title: "VP, Business Development" },
  ],
  "davis construction": [
    { name: "Brian Cronin", title: "VP, Business Development" },
  ],
  "rand construction": [
    { name: "Linda Rabbitt", title: "Chair & Founder" },
    { name: "Steve Boone", title: "Director, Business Development" },
  ],
  "harkins builders": [
    { name: "Gary Garofalo", title: "VP, Business Development" },
  ],
  "coakley & williams construction": [
    { name: "Corey Murphy", title: "Director, Preconstruction" },
  ],
  kiewit: [
    { name: "Glenn Higgins", title: "Senior VP, Business Development" },
    { name: "Gerardo Leclair", title: "VP, Business Development" },
    { name: "John Aherne", title: "VP, Business Development" },
  ],

  // === MEP Subcontractors ===
  "emcor group": [
    { name: "Jeff Margolis", title: "VP, Preconstruction Services" },
    { name: "Chikezie Nzewi", title: "Director, Energy Engineering" },
  ],
  bergelectric: [
    { name: "Shawn LePine", title: "VP, Preconstruction & Estimating" },
  ],
  rosendin: [
    { name: "Michael Holmes", title: "VP, PreConstruction" },
    { name: "Christopher Gerber", title: "Director, Preconstruction" },
    { name: "Brett Strohlein", title: "Director, Preconstruction" },
  ],
  "faith technologies": [
    { name: "Jack Brock", title: "VP, PreConstruction" },
  ],
  "tdindustries": [
    { name: "Joshua Robinson", title: "Director, Preconstruction" },
    { name: "Mark Christensen", title: "Director, Preconstruction" },
    { name: "Brian Sutton", title: "Director, Pre-Construction Multifamily" },
  ],
  limbach: [
    { name: "Michael McCann", title: "VP, Business Development" },
    { name: "Jayme Brooks", title: "VP, Preconstruction" },
  ],
  mckinstry: [
    { name: "Ash Awad", title: "President" },
    { name: "Dean Allen", title: "VP, Business Development" },
  ],
  "southland industries": [
    { name: "Ted Lynch", title: "President" },
    { name: "Kirk Beaudoin", title: "VP, Business Development" },
  ],
  acco: [
    { name: "Eric Massey", title: "Regional VP" },
    { name: "Jerry Ackerman", title: "Director, Business Development" },
  ],
  "comfort systems": [
    { name: "Bill Murdy", title: "Chairman" },
    { name: "Trent McKenna", title: "VP, Business Development" },
  ],
  akf: [
    { name: "David Cooper", title: "Principal, MEP Engineering" },
    { name: "Chris Cioffi", title: "Principal, Business Development" },
  ],
  "newcomb & boyd": [
    { name: "Mike Nezaj", title: "Principal, Mechanical Engineering" },
  ],
  "ams mechanical": [
    { name: "Jack Grelck", title: "Director, Business Development" },
  ],
  dynalectric: [
    { name: "Craig Snyder", title: "VP, Business Development" },
  ],

  // === Transmission, Distribution & Power ===
  "black & veatch": [
    { name: "Patrick Gallen", title: "Associate VP & Business Development Leader" },
    { name: "Allan Gilson", title: "Associate VP & Discipline Chief Engineer" },
  ],
  "quanta services": [
    { name: "Brian Standish", title: "VP, Business Development & Emergency Response" },
    { name: "Ricardo Schiavinato", title: "VP, Business Development & Strategy" },
    { name: "Nick Knievel", title: "VP, Business Development" },
  ],
  "myr group": [
    { name: "Rick Swartz", title: "President & CEO" },
    { name: "Betty Johnson", title: "Director, Business Development" },
  ],
  "pike electric": [
    { name: "Eric Pike", title: "Chairman & CEO" },
    { name: "Mark Mixer", title: "VP, Operations" },
  ],
  mastec: [
    { name: "Jose Mas", title: "President & CEO" },
    { name: "Robert Apple", title: "VP, Business Development" },
  ],
  "wesco international": [
    { name: "John Engel", title: "Chairman & CEO" },
    { name: "David Schulz", title: "VP, Sales" },
  ],
  "primoris services": [
    { name: "Tom McCormick", title: "President & CEO" },
  ],
  "burns & mcdonnell": [
    { name: "Monte Beery", title: "VP, Business Development" },
    { name: "Mark Mattei", title: "Global Director, Industrial Critical Infrastructure" },
    { name: "Jeffrey Casey", title: "Director, Infrastructure Strategy & Corporate Development" },
  ],
  "sargent & lundy": [
    { name: "Britt Miller", title: "Director, Business Development" },
  ],

  // === Civil Engineering ===
  "lippincott jacobs": [
    { name: "Deborah Vail", title: "Director of Business Development" },
  ],
  parsons: [
    { name: "James Valerio", title: "VP, Business Development" },
    { name: "Stephen O'Connor", title: "VP - Business Development Director" },
    { name: "Gretchen Gardener", title: "VP, Business Development Energy & Environment" },
  ],
  "tetra tech": [
    { name: "Stephen Delhomme", title: "VP, Engineering & Director" },
    { name: "Milton Mahanta", title: "Deputy General Manager, Business Development" },
    { name: "Richard Feeney", title: "VP, Engineering" },
  ],
  "kci technologies": [
    { name: "George Peck", title: "VP & Regional Practice Leader, MEP" },
    { name: "Karim Hemraj", title: "Director, Business Development" },
    { name: "Nadia Pimentel", title: "VP, Clean Energy Engineering" },
  ],
  "turner & townsend": [
    { name: "Charlotte Nichols", title: "Director, MEP Cost Management" },
    { name: "Paul Piotrowski", title: "Business Development Director" },
  ],
  eya: [
    { name: "Robin Bettarel", title: "Head of Multifamily Land Acquisition & Development" },
    { name: "Genevieve Jordan", title: "Director, Engineering" },
  ],
  "kimley-horn": [
    { name: "Steve Lefton", title: "CEO" },
    { name: "Amy Beckham", title: "Director, Business Development" },
  ],
  "michael baker international": [
    { name: "Tom Campbell", title: "President & CEO" },
    { name: "Kevin Grimm", title: "VP, Business Development" },
  ],
  atcs: [
    { name: "Ravi Ganvir", title: "President" },
  ],
  "rummel klepper & kahl": [
    { name: "Eric Boone", title: "Director, Business Development" },
  ],
  "whitman requardt": [
    { name: "Douglas Suess", title: "President & CEO" },
  ],
  "cha consulting": [
    { name: "Michael Carroll", title: "President & CEO" },
    { name: "Jeff Nelson", title: "Director, Business Development" },
  ],
  stantec: [
    { name: "Anna Kozicky", title: "Director, Business Development" },
  ],

  // === Manufacturing ===
  "siemens usa": [
    { name: "Barbara Humpton", title: "President & CEO" },
    { name: "David Stanton", title: "VP, Industrial Sales" },
  ],
  honeywell: [
    { name: "Vimal Kapur", title: "CEO" },
    { name: "Sarah Martin", title: "VP, Business Development" },
  ],
  "rockwell automation": [
    { name: "Blake Moret", title: "Chairman & CEO" },
    { name: "Frank Kulaszewski", title: "VP, Business Development" },
  ],
  "parker hannifin": [
    { name: "Jenny Parmentier", title: "Chair & CEO" },
    { name: "Andy Weeks", title: "VP, Sales" },
  ],
  "idex corporation": [
    { name: "Eric Ashleman", title: "President & CEO" },
  ],
  "curtiss-wright": [
    { name: "Lynn Bamford", title: "President & CEO" },
    { name: "Christopher Farkas", title: "VP, Business Development" },
  ],
  emerson: [
    { name: "Frederick Perreand", title: "Global VP, Supply Chain Operations" },
    { name: "Kevin Algar", title: "Co-VP, Manufacturing Production & Operations" },
    { name: "Ross Harris", title: "VP, Operations" },
  ],
  eaton: [
    { name: "Cory Little", title: "VP, Business Development & Sales Aerial Refueling" },
    { name: "Jessica Rote", title: "VP, Business Development Industrial Sector" },
    { name: "Jinchang Sheng", title: "VP, Business Development & Strategy" },
  ],

  // === Sciences & Systems ===
  saic: [
    { name: "Christopher Overson", title: "VP Senior Capture and Proposal Manager" },
    { name: "Gary Bradford", title: "VP, Enterprise Capture Management" },
    { name: "Alex Kilanski", title: "Global VP, Capture Management Markets & Mission Sector" },
  ],
  leidos: [
    { name: "Tom Bell", title: "President & CEO" },
    { name: "Roger Krone", title: "Board Chair" },
    { name: "Steven Chase", title: "VP, Business Development" },
  ],
  "booz allen": [
    { name: "Marc Melkonian", title: "National Director, Security Sector, Strategic Capture & Growth" },
    { name: "Darnell Reddick", title: "Project Director & Program Management Specialist" },
    { name: "Susan Holley", title: "Director, Business Development" },
  ],
  "icf international": [
    { name: "John Wasson", title: "Chair & CEO" },
    { name: "Bettina Welsh", title: "CFO" },
  ],
  peraton: [
    { name: "Stu Shea", title: "Chairman, President & CEO" },
    { name: "Tom Vice", title: "President, Space & Intelligence" },
  ],
  noblis: [
    { name: "Amr ElSawy", title: "President & CEO" },
    { name: "Mile Corrigan", title: "Chief Growth Officer" },
  ],

  // === Aerospace & Defense ===
  "l3harris": [
    { name: "Andrew Builta", title: "VP, Strategy, Business Development, Program Management, Space & Airborne Systems" },
    { name: "Matt Graziano", title: "VP, Strategy & Business Development, Maritime Sector" },
    { name: "Joseph Mack", title: "VP, Sales" },
  ],
  "bae systems": [
    { name: "Tom Arseneault", title: "President & CEO" },
    { name: "Mark Signorelli", title: "VP, Business Development" },
  ],
  "general dynamics": [
    { name: "Richard Toger", title: "VP, Sales & Marketing" },
    { name: "Buzz Shelley", title: "VP, Sales & Marketing" },
    { name: "John Whiteman", title: "VP, Sales & Marketing" },
  ],
  "northrop grumman": [
    { name: "Timothy Frei", title: "VP, Strategy & Business Development, Aeronautics Systems" },
    { name: "Jacqueline Schmoll", title: "VP, Business Development" },
    { name: "Jim Tapp", title: "VP, Corporate Business Development" },
  ],
  textron: [
    { name: "Scott Donnelly", title: "Chairman & CEO" },
    { name: "Frank Connor", title: "CFO" },
  ],
  heico: [
    { name: "Laurans Mendelson", title: "Chairman & CEO" },
    { name: "Eric Mendelson", title: "Co-President" },
  ],
};

export function getFallbackContacts(companyName: string): Contact[] | undefined {
  const norm = companyName.toLowerCase().trim();
  for (const [key, contacts] of Object.entries(FALLBACK)) {
    if (norm.includes(key) || key.includes(norm)) return contacts;
  }
  return undefined;
}
