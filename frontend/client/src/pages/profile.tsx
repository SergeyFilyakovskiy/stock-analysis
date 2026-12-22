import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { LogOut, Save } from "lucide-react";
import { authApi } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { useToast } from "@/hooks/use-toast";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

export default function ProfilePage() {
  const { user, logout, refreshProfile } = useAuth();
  const { toast } = useToast();

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [bio, setBio] = useState("");
  const [avatarUrl, setAvatarUrl] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  useEffect(() => {
    if (!user) return;
    setFirstName(user.first_name ?? "");
    setLastName(user.last_name ?? "");
    setBio(user.bio ?? "");
    setAvatarUrl(user.avatar_url ?? "");
  }, [user]);

  const saveProfile = useMutation({
    mutationFn: () =>
      authApi.updateProfile({
        first_name: firstName || null,
        last_name: lastName || null,
        bio: bio || null,
        avatar_url: avatarUrl || null,
      }),
    onSuccess: async () => {
      await refreshProfile();
      toast({ title: "Profile saved" });
    },
    onError: (e: Error) => toast({ title: "Save failed", description: e.message, variant: "destructive" }),
  });

  const changePassword = useMutation({
    mutationFn: () =>
      authApi.changePassword({ current_password: currentPassword, new_password: newPassword }),
    onSuccess: () => {
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      toast({ title: "Password changed" });
    },
    onError: (e: Error) => toast({ title: "Password change failed", description: e.message, variant: "destructive" }),
  });

  const passwordValid = newPassword.length >= 8 && newPassword === confirmPassword;
  const initials = [firstName[0], lastName[0]].filter(Boolean).join("").toUpperCase() || user?.email?.[0]?.toUpperCase() || "?";

  return (
    <div className="p-5 space-y-4 max-w-6xl mx-auto">
      <div>
        <h1 className="text-lg font-semibold">Account</h1>
        <p className="text-xs text-muted-foreground">Personal profile and security settings</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="bg-card border border-border rounded-lg p-5 space-y-4">
          <div className="flex items-center gap-4">
            <Avatar className="w-14 h-14">
              {user?.avatar_url && <AvatarImage src={user.avatar_url} />}
              <AvatarFallback className="text-lg bg-primary/20 text-primary">{initials}</AvatarFallback>
            </Avatar>
            <div className="min-w-0">
              <p className="text-sm font-medium truncate">{user?.full_name || user?.email}</p>
              <p className="text-xs text-muted-foreground truncate">{user?.email}</p>
              <div className="flex gap-2 mt-1">
                <Badge variant="secondary">{user?.role}</Badge>
                <Badge variant={user?.is_verified ? "default" : "outline"}>
                  {user?.is_verified ? "verified" : "unverified"}
                </Badge>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <Label htmlFor="first-name">First name</Label>
              <Input id="first-name" value={firstName} onChange={(e) => setFirstName(e.target.value)} maxLength={100} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="last-name">Last name</Label>
              <Input id="last-name" value={lastName} onChange={(e) => setLastName(e.target.value)} maxLength={100} />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="avatar-url">Avatar URL</Label>
            <Input id="avatar-url" value={avatarUrl} onChange={(e) => setAvatarUrl(e.target.value)} maxLength={500} placeholder="https://…" />
          </div>
          <div className="space-y-1">
            <Label htmlFor="bio">Bio</Label>
            <Textarea id="bio" value={bio} onChange={(e) => setBio(e.target.value)} maxLength={2048} rows={3} />
          </div>
          <Button size="sm" onClick={() => saveProfile.mutate()} disabled={saveProfile.isPending}>
            <Save className="w-3 h-3 mr-1" /> Save profile
          </Button>
        </div>

        <div className="space-y-4">
          <div className="bg-card border border-border rounded-lg p-5 space-y-3">
            <h2 className="text-sm font-medium">Change password</h2>
            <div className="space-y-1">
              <Label htmlFor="current-password">Current password</Label>
              <Input id="current-password" type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="new-password">New password (min 8 chars)</Label>
              <Input id="new-password" type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="confirm-password">Confirm new password</Label>
              <Input id="confirm-password" type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
            </div>
            {confirmPassword && newPassword !== confirmPassword && (
              <p className="text-xs text-destructive">Passwords do not match</p>
            )}
            <Button size="sm" onClick={() => changePassword.mutate()} disabled={!passwordValid || changePassword.isPending}>
              Change password
            </Button>
          </div>

          <div className="bg-card border border-border rounded-lg p-5 space-y-2">
            <h2 className="text-sm font-medium">Session</h2>
            <p className="text-xs text-muted-foreground">
              Signed in as {user?.email}. The session survives page reloads within this tab.
            </p>
            <Button size="sm" variant="destructive" onClick={logout}>
              <LogOut className="w-3 h-3 mr-1" /> Logout
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
