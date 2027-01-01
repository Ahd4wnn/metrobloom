// Sample plants for the three home page ideas. Prices are placeholders; care notes need the shops' check before launch.
export type Plant = {
  id: string; name: string; paise: number;
  hello: string; water: string; light: string; trouble: string; pets: string;
};

const chew = "Harmful if chewed. Keep me out of reach of cats, dogs and small children.";

export const plants: Plant[] = [
  { id: "snake", name: "Snake plant", paise: 44900, hello: "Forget about me. I mean it.",
    water: "Every two to three weeks, once the soil is dry all the way down.", light: "Nearly anywhere. I grow faster near a window.",
    trouble: "Too much water. Soft, yellow leaves mean stop.", pets: chew },
  { id: "areca", name: "Areca palm", paise: 89900, hello: "I'm a bit thirsty and a bit dramatic.",
    water: "When the top inch of soil is dry. In summer that can be twice a week.", light: "Bright, with a curtain between me and the hot sun.",
    trouble: "Dry air. A few brown tips are normal, so just trim them.", pets: "Safe around cats and dogs." },
  { id: "rubber", name: "Rubber plant", paise: 64900, hello: "Pick a spot for me and let me stay.",
    water: "About once a week, when the top inch of soil is dry.", light: "A bright room, a step back from the glass.",
    trouble: "Being moved around. I drop leaves when I'm unsettled.", pets: chew },
  { id: "monstera", name: "Monstera", paise: 119900, hello: "Give me room. I'm going to need it.",
    water: "About once a week, when the top inch of soil is dry.", light: "Bright, out of direct sun. Too dark, and my leaves don't split.",
    trouble: "Small corners. I can spread wider than a chair.", pets: chew },
  { id: "lily", name: "Peace lily", paise: 49900, hello: "I'll tell you when I'm thirsty.",
    water: "When the leaves start to droop. They're up again in a few hours.", light: "Soft light. I cope in a dim room, but flower less.",
    trouble: "Hot sun. It burns my leaves brown.", pets: chew },
  { id: "zz", name: "ZZ plant", paise: 54900, hello: "Going away for a month? I'll be fine.",
    water: "Every two to three weeks. If you're not sure, wait.", light: "Low light is fine. So is an office.",
    trouble: "Wet feet. Never leave water standing in my saucer.", pets: chew },
];
export const plant = (id: string) => plants.find((p) => p.id === id)!;
