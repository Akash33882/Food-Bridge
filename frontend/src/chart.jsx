import {Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';

export default function ImpactChart({data}) {
  return <div className="chart" aria-label="Estimated servings redistributed by day">
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{left: -20, right: 8, top: 12}}>
        <CartesianGrid vertical={false} stroke="#e4e9df"/>
        <XAxis dataKey="day" tickFormatter={day => day.slice(5)} axisLine={false} tickLine={false}/>
        <YAxis allowDecimals={false} axisLine={false} tickLine={false}/>
        <Tooltip/>
        <Bar dataKey="servings" name="Estimated servings" fill="#2c7457" radius={[6, 6, 0, 0]}/>
      </BarChart>
    </ResponsiveContainer>
  </div>;
}
