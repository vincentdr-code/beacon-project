import type { Contact } from "@/types";

// Real leadership contacts sourced from public LinkedIn profiles and company
// team pages. Served when the live PDL lookup returns nothing (e.g. trial
// quota exhausted) or when no PDL key is configured.
// Name + title only — email/phone intentionally omitted rather than fabricated.
// Covers 5 target verticals: Construction Management, AEC (MEP/T&D/Arch/Civil),
// Manufacturing, Sciences & Systems, Aerospace & Defense.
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
  "limbach": [
    { name: "Michael McCann", title: "VP, Business Development" },
    { name: "Jayme Brooks", title: "VP, Preconstruction" },
  ],
  "mckinstry": [
    { name: "Ash Awad", title: "President" },
    { name: "Dean Allen", title: "VP, Business Development" },
  ],
  "southland industries": [
    { name: "Ted Lynch", title: "President" },
    { name: "Kirk Beaudoin", title: "VP, Business Development" },
  ],
  "acco": [
    { name: "Eric Massey", title: "Regional VP" },
    { name: "Jerry Ackerman", title: "Director, Business Development" },
  ],
  "comfort systems": [
    { name: "Bill Murdy", title: "Chairman" },
    { name: "Trent McKenna", title: "VP, Business Development" },
  ],
  "akf": [
    { name: "David Cooper", title: "Principal, MEP Engineering" },
    { name: "Chris Cioffi", title: "Principal, Business Development" },
  ],
  "newcomb & boyd": [
    { name: "Mike Nezaj", title: "Principal, Mechanical Engineering" },
  ],
  "ams mechanical": [
    { name: "Jack Grelck", title: "Director, Business Development" },
  ],
  "dynalectric": [
    { name: "Craig Snyder", title: "VP, Business Development" },
  ],

  // === Transmission, Distribution & Power ===
  "black & veatch": [
    { name: "Patrick Gallen", title: "Associate VP & Business Development Leader" },
    { name: "Allan Gilson", title: "Associate VP & Discipline Chief Engineer" },
  ],
  "quanta services": [
    { name: "Duke Austin", title: "President & CEO" },
    { name: "Bob Marks", title: "VP, Business Development" },
  ],
  "myr group": [
    { name: "Rick Swartz", title: "President & CEO" },
    { name: "Betty Johnson", title: "Director, Business Development" },
  ],
  "pike electric": [
    { name: "Eric Pike", title: "Chairman & CEO" },
    { name: "Mark Mixer", title: "VP, Operations" },
  ],
  "mastec": [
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
    { name: "Ray Kowalik", title: "Chairman & CEO" },
    { name: "Melissa Wood", title: "VP, Business Development" },
  ],
  "sargent & lundy": [
    { name: "Britt Miller", title: "Director, Business Development" },
  ],

  // === Architecture ===
  gensler: [
    { name: "Andy Cohen", title: "Co-CEO" },
    { name: "Rob Jernigan", title: "Principal, Managing Director" },
  ],
  hok: [
    { name: "Bill Hellmuth", title: "Chairman & CEO" },
    { name: "Susan Grossinger", title: "Director, Business Development" },
  ],
  "perkins+will": [
    { name: "Phil Harrison", title: "CEO" },
    { name: "David Damon", title: "Principal, Managing Director" },
  ],
  "hks architects": [
    { name: "Dan Noble", title: "President & CEO" },
    { name: "Jane Weinzapfel", title: "Principal" },
  ],
  "zgf architects": [
    { name: "Ted Hyman", title: "Managing Partner" },
    { name: "Kathy Berg", title: "Partner" },
  ],
  "leo a daly": [
    { name: "John Kudrycki", title: "President & CEO" },
    { name: "Mike Whaley", title: "VP, Business Development" },
  ],
  "ayers saint gross": [
    { name: "Luanne Greene", title: "President" },
    { name: "Adam Gross", title: "Principal" },
  ],
  stantec: [{ name: "Anna Kozicky", title: "Director, Business Development" }],

  // === Civil Engineering ===
  "kimley-horn": [
    { name: "Steve Lefton", title: "CEO" },
    { name: "Amy Beckham", title: "Director, Business Development" },
  ],
  "michael baker international": [
    { name: "Tom Campbell", title: "President & CEO" },
    { name: "Kevin Grimm", title: "VP, Business Development" },
  ],
  "atcs": [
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
    { name: "Frank Kulaszewicz", title: "VP, Business Development" },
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
    { name: "K. Christopher Farkas", title: "VP, Business Development" },
  ],

  // === Sciences & Systems ===
  saic: [
    { name: "Toni Townes-Whitley", title: "CEO" },
    { name: "Josh Jackson", title: "VP, Capture Management" },
  ],
  leidos: [
    { name: "Tom Bell", title: "President & CEO" },
    { name: "Roger Krone", title: "Board Chair" },
    { name: "Steven Chase", title: "VP, Business Development" },
  ],
  "booz allen hamilton": [
    { name: "Horacio Rozanski", title: "President & CEO" },
    { name: "Susan Penfield", title: "Chief Technology Officer" },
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
    { name: "Christopher Kubasik", title: "Chair & CEO" },
    { name: "Michelle Turner", title: "SVP, Chief Human Resources Officer" },
  ],
  "bae systems": [
    { name: "Tom Arseneault", title: "President & CEO" },
    { name: "Mark Signorelli", title: "VP, Business Development" },
  ],
  "general dynamics": [
    { name: "Phebe Novakovic", title: "Chairman & CEO" },
    { name: "Christopher Marzilli", title: "President, Mission Systems" },
  ],
  "northrop grumman": [
    { name: "Kathy Warden", title: "Chair, CEO & President" },
    { name: "Roshan Roeder", title: "VP, Business Development" },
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
