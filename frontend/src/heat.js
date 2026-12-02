/** Beaker temperature: perfectly insulated, glass heat capacity ignored,
 *  every addition arrives at 25 °C. Only strong acid + strong base heat. */
export const ROOM_C = 25;

/** Moles of water formed so far by strong H+ meeting strong OH-.
 *  strong: { speciesId: { h, oh } } ions released per formula unit. */
export function strongWater(moles, strong) {
  let h = 0, oh = 0;
  for (const [species, n] of Object.entries(moles)) {
    h += n * (strong[species]?.h || 0);
    oh += n * (strong[species]?.oh || 0);
  }
  return Math.min(h, oh);
}

export function nextTemperature({ oldMl, oldC, addMl, newWaterMol, constants }) {
  const totalMl = oldMl + addMl;
  const mixed = (oldMl * oldC + addMl * ROOM_C) / totalMl;
  const joules = -constants.neutralisation_strong * 1000 * newWaterMol;
  return mixed + joules / (totalMl * constants.solution_density * constants.heat_capacity_water);
}
