import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer } from "recharts";

/** Six skills on one shape. Loaded on demand so the chart library stays out of the main bundle. */
export default function SkillRadar({ data }: { data: { skill: string; score: number }[] }) {
  return (
    <div className="radar" role="img" aria-label={`Skill profile: ${data.map((d) => `${d.skill} ${d.score}`).join(", ")}`}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} outerRadius="72%">
          <PolarGrid />
          <PolarAngleAxis dataKey="skill" tick={{ fontSize: 12 }} />
          <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
          <Radar dataKey="score" isAnimationActive={false} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
