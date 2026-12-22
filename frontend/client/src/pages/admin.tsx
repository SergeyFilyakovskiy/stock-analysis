import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { authApi, forecastApi } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

const ROLES = ["user", "analyst", "admin"];

export default function AdminPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isAdmin = user?.role === "admin";

  const { data: users } = useQuery({
    queryKey: ["admin-users"],
    queryFn: authApi.listUsers,
    enabled: isAdmin,
  });
  const { data: overrides } = useQuery({
    queryKey: ["admin-role-overrides"],
    queryFn: forecastApi.listRoleOverrides,
    enabled: isAdmin,
  });

  const setAuthRole = useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) => authApi.setRole(id, role),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
  });
  const setOverride = useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) =>
      role === "jwt" ? forecastApi.clearRoleOverride(id) : forecastApi.setRoleOverride(id, role),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin-role-overrides"] }),
  });

  if (!isAdmin) {
    return (
      <div className="p-5 max-w-6xl mx-auto">
        <div className="bg-card border border-border rounded-lg p-6 text-sm text-muted-foreground">
          Admin access required.
        </div>
      </div>
    );
  }

  const overrideFor = (id: string) => overrides?.find((o) => o.user_id === id)?.role ?? "jwt";
  const error = setAuthRole.error ?? setOverride.error;

  return (
    <div className="p-5 space-y-4 max-w-6xl mx-auto">
      <div>
        <h1 className="text-lg font-semibold">User roles</h1>
        <p className="text-xs text-muted-foreground">
          Platform role comes from auth-service JWT. Forecast override applies only inside
          forecast-service and wins over the JWT role there.
        </p>
      </div>
      {error && <p className="text-xs text-destructive">{String(error)}</p>}
      <div className="bg-card border border-border rounded-lg overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>User</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Platform role</TableHead>
              <TableHead>Forecast override</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {(users ?? []).map((u) => (
              <TableRow key={u.id}>
                <TableCell>
                  <div className="text-sm">{u.email}</div>
                  <div className="text-xs text-muted-foreground">{u.full_name ?? "—"}</div>
                </TableCell>
                <TableCell>
                  <Badge variant={u.is_active ? "default" : "secondary"}>
                    {u.is_active ? "active" : "disabled"}
                  </Badge>
                </TableCell>
                <TableCell>
                  <Select
                    value={u.role}
                    onValueChange={(role) => setAuthRole.mutate({ id: u.id, role })}
                    disabled={u.id === user?.id}
                  >
                    <SelectTrigger className="w-32 h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {ROLES.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </TableCell>
                <TableCell>
                  <Select
                    value={overrideFor(u.id)}
                    onValueChange={(role) => setOverride.mutate({ id: u.id, role })}
                  >
                    <SelectTrigger className="w-32 h-8"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="jwt">from JWT</SelectItem>
                      {ROLES.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </TableCell>
              </TableRow>
            ))}
            {(users?.length ?? 0) === 0 && (
              <TableRow><TableCell colSpan={4} className="text-center text-muted-foreground py-8">No users</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </div>
      <p className="text-xs text-muted-foreground">
        Changing your own platform role is disabled to avoid locking yourself out.
      </p>
    </div>
  );
}
